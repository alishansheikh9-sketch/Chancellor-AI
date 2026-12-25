"""
Chancellor AI — Phase 9: QLoRA Fine-Tuning Script (Qwen3-4B)
==============================================================
Uses Unsloth + QLoRA (4-bit) on RTX 5060 (8GB VRAM, sm_120) to fine-tune
Qwen3-4B-Instruct on the Chancellor Electronics dataset.

Goal: Teach the model Saddar mobile market conversational tone (English + Roman Urdu),
      grounded reading of [Product Record] context, PTA/JV/CPID/battery terminology,
      and out-of-domain / unknown-product refusal — WITHOUT memorizing live prices or stock.

Usage:
    # Step 1: Smoke test (3 steps, 6 examples)
    .\.venv-finetuning\Scripts\python.exe finetuning/train.py --smoke-test

    # Step 2: Full training (3 epochs on train.jsonl with val.jsonl evaluation)
    .\.venv-finetuning\Scripts\python.exe finetuning/train.py

Output:
    finetuning/chancellor_lora/    — LoRA adapter + tokenizer
    finetuning/training_log.json   — Loss, duration, peak VRAM stats
"""

import argparse
import json
import os
import sys
import time

os.environ["HF_HUB_OFFLINE"] = "0"
os.environ["TRANSFORMERS_OFFLINE"] = "0"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import torch
from datasets import Dataset
from unsloth import FastLanguageModel
from unsloth.chat_templates import get_chat_template
from trl import SFTTrainer, SFTConfig

# ── Configuration ─────────────────────────────────────────────────────────────
MODEL_NAME     = "unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit"
MAX_SEQ_LENGTH = 768
LORA_RANK      = 16
LORA_ALPHA     = 16
LORA_DROPOUT   = 0.0
LOAD_IN_4BIT   = True

BASE_DIR       = os.path.dirname(__file__)
TRAIN_PATH     = os.path.join(BASE_DIR, "train.jsonl")
VAL_PATH       = os.path.join(BASE_DIR, "val.jsonl")
OUTPUT_DIR     = os.path.join(BASE_DIR, "chancellor_lora")
LOG_PATH       = os.path.join(BASE_DIR, "training_log.json")

BATCH_SIZE     = 1
GRAD_ACCUM     = 4
LEARNING_RATE  = 2e-4
TRAIN_EPOCHS   = 3


def load_jsonl(path: str, limit: int | None = None) -> Dataset:
    records = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
                if limit and len(records) >= limit:
                    break
    return Dataset.from_list(records)


def main():
    parser = argparse.ArgumentParser(description="Chancellor AI Phase 9 QLoRA Training")
    parser.add_argument("--smoke-test", action="store_true", help="Run a 3-step smoke test on 6 examples")
    parser.add_argument("--epochs", type=int, default=TRAIN_EPOCHS)
    parser.add_argument("--max-seq-len", type=int, default=MAX_SEQ_LENGTH)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        print("[ERROR] CUDA GPU is required. Run with .venv-finetuning.")
        sys.exit(1)

    torch.cuda.reset_peak_memory_stats(0)
    start_time = time.time()

    print("=" * 65)
    print(f"Chancellor AI — Phase 9 QLoRA Training ({'SMOKE TEST' if args.smoke_test else 'FULL RUN'})")
    print(f"GPU        : {torch.cuda.get_device_name(0)} ({torch.cuda.get_device_capability(0)})")
    print(f"Base Model : {MODEL_NAME}")
    print(f"Seq Length : {args.max_seq_len} | Batch: {BATCH_SIZE} x GradAccum: {GRAD_ACCUM}")
    print("=" * 65)

    # 1. Load 4-bit base model
    print("[1/5] Loading 4-bit Qwen3-4B model...")
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=MODEL_NAME,
        max_seq_length=args.max_seq_len,
        dtype=None,
        load_in_4bit=LOAD_IN_4BIT,
    )

    # 2. Apply LoRA adapters
    print("[2/5] Attaching LoRA adapters...")
    model = FastLanguageModel.get_peft_model(
        model,
        r=LORA_RANK,
        lora_alpha=LORA_ALPHA,
        lora_dropout=LORA_DROPOUT,
        target_modules=[
            "q_proj", "k_proj", "v_proj", "o_proj",
            "gate_proj", "up_proj", "down_proj",
        ],
        bias="none",
        use_gradient_checkpointing="unsloth",
        random_state=42,
    )

    # 3. Prepare datasets with Qwen3 ChatML template
    print("[3/5] Formatting train & validation datasets...")
    tokenizer = get_chat_template(tokenizer, chat_template="qwen-2.5")

    def format_fn(batch):
        texts = [
            tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)
            for msgs in batch["messages"]
        ]
        return {"text": texts}

    train_raw = load_jsonl(TRAIN_PATH, limit=6 if args.smoke_test else None)
    val_raw   = load_jsonl(VAL_PATH,   limit=4 if args.smoke_test else None)

    train_ds = train_raw.map(format_fn, batched=True, remove_columns=train_raw.column_names)
    val_ds   = val_raw.map(format_fn,   batched=True, remove_columns=val_raw.column_names)
    print(f"[Dataset] Train: {len(train_ds)} | Val: {len(val_ds)}")

    # 4. SFTConfig & Trainer
    print("[4/5] Configuring SFTTrainer...")
    out_dir = os.path.join(BASE_DIR, "smoke_test_out") if args.smoke_test else OUTPUT_DIR
    sft_config = SFTConfig(
        output_dir=out_dir,
        dataset_text_field="text",
        max_length=args.max_seq_len,
        packing=False,
        per_device_train_batch_size=BATCH_SIZE,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=GRAD_ACCUM,
        learning_rate=LEARNING_RATE,
        num_train_epochs=1 if args.smoke_test else args.epochs,
        max_steps=3 if args.smoke_test else -1,
        warmup_steps=1 if args.smoke_test else 5,
        logging_steps=1 if args.smoke_test else 5,
        eval_strategy="no" if args.smoke_test else "epoch",
        save_strategy="no" if args.smoke_test else "epoch",
        save_total_limit=2,
        fp16=not torch.cuda.is_bf16_supported(),
        bf16=torch.cuda.is_bf16_supported(),
        optim="adamw_8bit",
        lr_scheduler_type="cosine",
        weight_decay=0.01,
        dataset_num_proc=1,
        report_to="none",
        seed=42,
    )

    trainer = SFTTrainer(
        model=model,
        processing_class=tokenizer,
        train_dataset=train_ds,
        eval_dataset=None if args.smoke_test else val_ds,
        args=sft_config,
    )

    # 5. Train
    print("[5/5] Starting training...")
    stats = trainer.train()
    elapsed = round(time.time() - start_time, 2)
    peak_vram_gb = round(torch.cuda.max_memory_allocated(0) / 1e9, 3)

    print("\n" + "=" * 65)
    print(f"Training Finished ({'SMOKE TEST' if args.smoke_test else 'FULL RUN'})")
    print(f"  Global Steps : {stats.global_step}")
    print(f"  Train Loss   : {stats.training_loss:.4f}")
    print(f"  Duration     : {elapsed}s")
    print(f"  Peak VRAM    : {peak_vram_gb} GB / {round(torch.cuda.get_device_properties(0).total_memory/1e9, 2)} GB")
    print("=" * 65)

    if not args.smoke_test:
        model.save_pretrained(OUTPUT_DIR)
        tokenizer.save_pretrained(OUTPUT_DIR)
        print(f"[Saved] Adapter & tokenizer -> {OUTPUT_DIR}")

        log_data = {
            "base_model": MODEL_NAME,
            "gpu": torch.cuda.get_device_name(0),
            "train_examples": len(train_ds),
            "val_examples": len(val_ds),
            "epochs": args.epochs,
            "max_seq_length": args.max_seq_len,
            "lora_rank": LORA_RANK,
            "lora_alpha": LORA_ALPHA,
            "global_step": stats.global_step,
            "training_loss": round(float(stats.training_loss), 4),
            "duration_seconds": elapsed,
            "peak_vram_gb": peak_vram_gb,
            "log_history": trainer.state.log_history,
        }
        with open(LOG_PATH, "w", encoding="utf-8") as f:
            json.dump(log_data, f, indent=2)
        print(f"[Saved] Training logs -> {LOG_PATH}")


if __name__ == "__main__":
    main()
