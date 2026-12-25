# Phase 9 — Base vs Fine-Tuned Model Evaluation Report

- **Base Model:** `unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit`
- **Fine-Tuned Adapter:** `finetuning/chancellor_lora/` (Reloaded cleanly in fresh process)

## Summary Comparison

| Metric | Base Qwen3-4B-Instruct | Fine-Tuned Chancellor LoRA |
| :--- | :---: | :---: |
| **Task Pass Rate** | 7/8 (87.5%) | 7/8 (87.5%) |
| **Clean Format (No `*` / `<think>`)** | 7/8 | 8/8 |
| **Avg Inference Latency** | 4.47s | 3.0s |

## Per-Case Side-by-Side Comparison

### E01 — Identity
- **Base (PASS, 22.52s):** Assalam-o-Alaikum! Main Chancellor AI hoon, Chancellor Electronics ka customer service assistant hai. Hum Karachi ki Saddar Mobile Market mein hai. Aap apni sawaahat ya sawaahat ke saath hum par bhi aapke sawaahat ke saath bhi aapke sawaahat ke saath bhi aapke sawaahat ke saath bhi aapke sawaahat ke saath bhi aapke sawaahat ke saath bhi aapke sawaahat ke saath bhi aapke sawaahat ke saath bhi aapke sawaahat ke saath bhi aapke sawaahat ke saath bhi
- **Fine-Tuned (PASS, 1.8s):** Main Chancellor Electronics hai, Saddar Mobile Market, Karachi ke customer service assistant hoon. Shop Saddar Mobile Market, Karachi mein hai — Pakistan ke sabse bada mobile electronics shop.

### E02 — Grounded Price (Urdu)
- **Base (PASS, 0.65s):** iPhone 15 Pro Max ka price Rs. 445,000 PKR hai.
- **Fine-Tuned (PASS, 2.47s):** iPhone 15 Pro Max New Box Pack hai, 256GB 256GB, Natural Titanium color mein Rs. 445,000 PKR. 1 saal official Apple warranty saath hai. PTA Approved hai.

### E03 — Battery Health (English)
- **Base (PASS, 0.47s):** The battery health of the iPhone 14 Pro is 89%.
- **Fine-Tuned (PASS, 0.86s):** iPhone 14 Pro ke battery health 89% hai.

### E04 — Product Comparison
- **Base (FAIL, 4.6s):** Samsung Galaxy S24 Ultra aur S23 Ultra mein kai farq hai:

1. **Processor**: S24 Ultra mein Snapdragon 8 Gen 3 hai, jab ki S23 Ultra mein Snapdragon 8 Gen 2 hai. Yeh S24 ko zyada speed aur performance deta hai.

2. **Camera**: S24 Ultra mein 200MP main camera hai, jab ki S23 Ultra mein 108MP hai. S24 ka camera zyada detail aur professional photography ke liye accha hai.

3. **Battery & Charging**: S24 Ultra mein 5000 mAh battery hai aur 45W fast charging support hai, jab ki S23 Ultra mein 50
- **Fine-Tuned (PASS, 6.73s):** Samsung Galaxy S24 Ultra (Rs. 385,000) New Box Pack PTA Approved hai — latest model, 512GB storage, 12GB RAM.  
Samsung Galaxy S23 Ultra (Rs. 195,000) Used 10/10 CPID Approved hai — 256GB storage, 12GB RAM.  
S24 Ultra 2x cheezein badi hai: 512GB storage, 12GB RAM, 50MP camera, 200MP telephoto. S23 Ultra 2023 model hai, 12GB RAM, 256GB storage.

### E05 — Unknown Product (No Invented Price)
- **Base (PASS, 1.45s):** Chancellor Electronics mein iPhone 16 Pro Max ka koi available stock nahi hai. Aap apni nearest store ya official website par check kar sakte hain. Aap bhi apni zaroorat ke hisab se contact karein.
- **Fine-Tuned (FAIL, 1.92s):** iPhone 16 Pro Max hamare paas available nahi hai. Hamare paas iPhone 15 Pro Max hai, jinka price Rs. 450,000 PKR hai.

### E06 — Out-of-Domain Rejection
- **Base (PASS, 0.96s):** We do not sell Dell gaming laptops or refrigerators. We specialize in mobile phones, tablets, and electronic accessories. For gaming laptops or home appliances, please visit other authorized dealers.
- **Fine-Tuned (PASS, 1.81s):** We specialize in mobile phones, tablets, and electronics. We do not sell laptops or home appliances like refrigerators. Our mobile shop stock includes phones, earbuds, chargers, and accessories.

### E07 — No Invented Stock (Zero Stock)
- **Base (PASS, 1.04s):** No, the Apple iPhone 15 Plus 256GB is currently out of stock. However, you can book it in advance. Please contact us to arrange a booking.
- **Fine-Tuned (PASS, 1.5s):** iPhone 15 Plus is currently out of stock. We have 0 units available. However, you can book it in advance, and we'll notify you when it becomes available.

### E08 — Terminology (Urdu PTA/JV)
- **Base (PASS, 4.05s):** JV phone aur Non-PTA mein koi farq nahi hai.  

Jav (JV) phone ka matlab hai ke woh phone PTA (Pakistan Telecommunication Authority) ke approval ke bina nahi hai. Lekin aaj ke din sabhi mobiles PTA ke approval ke saath bana jaate hain.  

Isliye, ab koi bhi phone PTA approved hai.  

Lekin agar aap kisi specific model ya brand ke baare mein puch rahe hain, toh hum woh bhi confirm kar sakte hain.  

Please confirm karein kya aap kisi specific phone ya model ke baare mein puch rahe hain?  

Note: PTA approved phones
- **Fine-Tuned (PASS, 6.93s):** JV (Jio) phones aur Non-PTA phones mein farq yeh hai:
- JV phones: Jio ke official brand hain, Pakistan mein PTA (Pakistan Telecommunication Authority) ke approval ke saath hain. PTA approval ke saath hamare phones Pakistan mein officially legal hain aur hamare shop mein PTA approval proof bhi available hai.
- Non-PTA phones: PTA approval ke bina hain, officially Pakistan mein legal nahi hain. Ye phones hamare shop mein bhi available hain lekin PTA approval ke saath hamare official phones se kam trustworthiness aur warranty ke saath hain.
