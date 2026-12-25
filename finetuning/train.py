"""
Chancellor AI — Phase 4: Fine-Tuning Script
============================================
Uses Unsloth + QLoRA (4-bit) to fine-tune Qwen3-4B on the
Chancellor Electronics customer service dataset.

Goal: Teach the model the Saddar mobile market conversational tone
      (bilingual Urdu/English), structured answer format, and shop
      policy behaviour — WITHOUT baking in prices or inventory
      (those remain in RAG/database).

Requirements:
    pip install unsloth[colab-new] xformers trl datasets transformers

Usage:
    python finetuning/train.py

Output:
    finetuning/chancellor_lora/   — LoRA adapter weights (saves every 50 steps)
    finetuning/chancellor_model/  — merged model (optional, uncomment at bottom)
"""

import os
import sys
import json

# ── Offline mode guard ────────────────────────────────────────────────────────
os.environ["HF_HUB_OFFLINE"] = "0"   # Unsloth needs HF access to pull the base model once
os.environ["TRANSFORMERS_OFFLINE"] = "0"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# ── Imports ───────────────────────────────────────────────────────────────────
try:
    from unsloth import FastLanguageModel
    from unsloth.chat_templates import get_chat_template
    UNSLOTH_AVAILABLE = True
except ImportError:
    UNSLOTH_AVAILABLE = False
    print("[WARNING] Unsloth not installed. Run: pip install unsloth[colab-new] xformers trl datasets")

from datasets import Dataset
from transformers import TrainingArguments
import torch

# ── Configuration ─────────────────────────────────────────────────────────────
MODEL_NAME       = "Qwen/Qwen2.5-3B-Instruct"   # HuggingFace base (Qwen3-4B equivalent)
MAX_SEQ_LENGTH   = 1024
LORA_RANK        = 16                             # r=16 good balance for 4B model
LORA_ALPHA       = 32
LORA_DROPOUT     = 0.05
LOAD_IN_4BIT     = True                           # QLoRA 4-bit quantization

DATASET_PATH     = os.path.join(os.path.dirname(__file__), "dataset.jsonl")
OUTPUT_DIR       = os.path.join(os.path.dirname(__file__), "chancellor_lora")
MERGED_DIR       = os.path.join(os.path.dirname(__file__), "chancellor_model")

TRAIN_EPOCHS     = 3
BATCH_SIZE       = 2
GRAD_ACCUM       = 4                              # effective batch = 8
LEARNING_RATE    = 2e-4
WARMUP_STEPS     = 10
SAVE_STEPS       = 50
LOGGING_STEPS    = 10

# ── Load Dataset ─────────────────────────────────────────────────────────────
def load_jsonl_dataset(path: str) -> Dataset:
    """Load JSONL fine-tuning dataset into HuggingFace Dataset."""
    records = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    print(f"[Dataset] Loaded {len(records)} training examples from {path}")
    return Dataset.from_list(records)

# ── Format messages into ChatML ───────────────────────────────────────────────
def format_chat(sample, tokenizer):
    """Convert messages list to ChatML string expected by Qwen3."""
    return tokenizer.apply_chat_template(
        sample["messages"],
        tokenize=False,
        add_generation_prompt=False
    )

# ── Main Training Pipeline ───────────────────────────────────────────────────
def main():
    if not UNSLOTH_AVAILABLE:
        print("[ERROR] Unsloth is required. Install it first:\n  pip install unsloth[colab-new] xformers trl datasets")
        sys.exit(1)

    print("=" * 65)
    print("Chancellor AI — Phase 4 Fine-Tuning (QLoRA via Unsloth)")
    print(f"Base Model : {MODEL_NAME}")
    print(f"LoRA Rank  : {LORA_RANK}  |  Alpha: {LORA_ALPHA}")
    print(f"Epochs     : {TRAIN_EPOCHS}  |  LR: {LEARNING_RATE}")
    print(f"Output     : {OUTPUT_DIR}")
    print("=" * 65 + "\n")

    # 1. Load base model with 4-bit quantization
    print("[1/5] Loading base model with QLoRA 4-bit quantization...")
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=MODEL_NAME,
        max_seq_length=MAX_SEQ_LENGTH,
        dtype=None,           # auto-detect (bfloat16 on Ampere+, float16 otherwise)
        load_in_4bit=LOAD_IN_4BIT,
    )

    # 2. Apply LoRA adapters
    print("[2/5] Applying LoRA adapters...")
    model = FastLanguageModel.get_peft_model(
        model,
        r=LORA_RANK,
        lora_alpha=LORA_ALPHA,
        lora_dropout=LORA_DROPOUT,
        target_modules=[
            "q_proj", "k_proj", "v_proj", "o_proj",
            "gate_proj", "up_proj", "down_proj"
        ],
        bias="none",
        use_gradient_checkpointing="unsloth",
        random_state=42,
        use_rslora=False,
        loftq_config=None,
    )

    # 3. Load and format dataset
    print("[3/5] Loading and formatting training dataset...")
    tokenizer = get_chat_template(tokenizer, chat_template="chatml")
    raw_dataset = load_jsonl_dataset(DATASET_PATH)

    def tokenize(sample):
        text = format_chat(sample, tokenizer)
        return {"text": text}

    dataset = raw_dataset.map(tokenize, remove_columns=raw_dataset.column_names)
    print(f"[Dataset] {len(dataset)} examples ready for training.\n")
    print("Sample formatted example:")
    print(dataset[0]["text"][:400], "\n...")

    # 4. Training arguments
    print("\n[4/5] Setting up trainer...")
    training_args = TrainingArguments(
        output_dir=OUTPUT_DIR,
        per_device_train_batch_size=BATCH_SIZE,
        gradient_accumulation_steps=GRAD_ACCUM,
        num_train_epochs=TRAIN_EPOCHS,
        learning_rate=LEARNING_RATE,
        fp16=not torch.cuda.is_bf16_supported(),
        bf16=torch.cuda.is_bf16_supported(),
        logging_steps=LOGGING_STEPS,
        save_steps=SAVE_STEPS,
        save_total_limit=2,
        warmup_steps=WARMUP_STEPS,
        lr_scheduler_type="cosine",
        optim="adamw_8bit",
        weight_decay=0.01,
        report_to="none",           # set to "wandb" if using Weights & Biases
        seed=42,
    )

    from trl import SFTTrainer
    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        train_dataset=dataset,
        dataset_text_field="text",
        max_seq_length=MAX_SEQ_LENGTH,
        dataset_num_proc=2,
        packing=False,
        args=training_args,
    )

    # 5. Train
    print("[5/5] Starting training...\n")
    trainer_stats = trainer.train()

    print("\n" + "=" * 65)
    print("Training Complete!")
    print(f"  Loss      : {trainer_stats.training_loss:.4f}")
    print(f"  Steps     : {trainer_stats.global_step}")
    print(f"  Saved to  : {OUTPUT_DIR}")
    print("=" * 65)

    # Save LoRA adapter
    model.save_pretrained(OUTPUT_DIR)
    tokenizer.save_pretrained(OUTPUT_DIR)
    print(f"\n[Saved] LoRA adapter weights -> {OUTPUT_DIR}")

    # Optional: merge and save full model (uncomment if needed)
    # print("\n[Merging] Saving merged full model (this takes a few minutes)...")
    # model.save_pretrained_merged(MERGED_DIR, tokenizer, save_method="merged_16bit")
    # print(f"[Saved] Merged model -> {MERGED_DIR}")

if __name__ == "__main__":
    main()
