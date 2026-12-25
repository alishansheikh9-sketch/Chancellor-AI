
import ollama

response = ollama.chat(
    model="qwen3:4b",
    messages=[
        {
            "role": "user",
            "content": "Introduce yourself as Chancellor AI in simple English."
        }
    ]
)

print(response["message"]["content"])
