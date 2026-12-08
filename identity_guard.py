import base64
import re
import json
from cryptography.fernet import Fernet
from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine, DeanonymizeEngine
from presidio_anonymizer.entities import RecognizerResult, OperatorResult, OperatorConfig
from presidio_anonymizer.operators import Decrypt

# Provide a secure 32-byte key for AES-256 encryption (In production, load this securely from an environment variable or key vault)
crypto_key = "this_is_a_secret_32_bytes_key!!!" 

analyzer = AnalyzerEngine()
anonymizer = AnonymizerEngine()

text = "My full name is John Smith and my wife is Jane Smith. My cellphone nymber is 1-404-468-0678. Our address is 'South San Francisco, California'. My Social Security Number is 257-01-9529. Jane email is jane.smith@test.com. THe IP address is 65.52.42.21."

### ENCRYPT Process ###

analyzer_results = analyzer.analyze(text=text,entities=["PERSON","US_SSN","LOCATION","PHONE_NUMBER","EMAIL_ADDRESS", "CREDIT_CARD", "CRYPTO", "IBAN_CODE", "IP_ADDRESS", "MAC_ADDRESS"],language="en")

custom_operators = {
    # Encrypt the PERSON entity using your secret key
    "PERSON": OperatorConfig(
        "encrypt", 
        {"key": crypto_key}
    ),
        "PHONE_NUMBER": OperatorConfig(
        "encrypt", 
        {"key": crypto_key}
    ),
        "LOCATION": OperatorConfig(
        "encrypt", 
        {"key": crypto_key}
    ),
        "US_SSN": OperatorConfig(
        "encrypt", 
        {"key": crypto_key}
    ),
        "EMAIL_ADDRESS": OperatorConfig(
        "encrypt", 
        {"key": crypto_key}
    ),
        "CREDIT_CARD": OperatorConfig(
        "encrypt", 
        {"key": crypto_key}
    ),
        "CRYPTO": OperatorConfig(
        "encrypt", 
        {"key": crypto_key}
    ),
        "IBAN_CODE": OperatorConfig(
        "encrypt", 
        {"key": crypto_key}
    ),
        "IP_ADDRESS": OperatorConfig(
        "encrypt", 
        {"key": crypto_key}
    ),
        "MAC_ADDRESS": OperatorConfig(
        "encrypt", 
        {"key": crypto_key}
        )
    
}

# 2. Run the anonymizer with the encryption configuration
anonymized_result = anonymizer.anonymize(
    text=text,
    analyzer_results=analyzer_results,
    operators=custom_operators
)

#Original query before it pass to LLM
print("--- Original query before it pass to LLM ---")
print(text)

#### ADD PREFIX #####
unique_item_texts = list(set([item.text for item in anonymized_result.items]))

next_text = anonymized_result.text

for original_match_text in unique_item_texts:
    # Create the replacement string
    replacement_string = original_match_text + "tarangenc"
    escaped_match = re.escape(original_match_text)
    next_text = re.sub(escaped_match, replacement_string, next_text)

print("\n--- Encrypted Text ready to pass to LLM  ---")
print(next_text)

#### DECRYPT PROCESS ####

# # Initialize the engine:
engine2 = DeanonymizeEngine()

# Invoke the deanonymize function with the text, anonymizer results
# and a 'decrypt' operator to get the original text as output.
deanonymized_result = engine2.deanonymize(
    text=anonymized_result.text,
    entities=anonymized_result.items,
    operators={"DEFAULT": OperatorConfig("decrypt", {"key": crypto_key})},
)


# 1. Initialize the Decrypt operator
try:
    decryptor = Decrypt()
except Exception as e:
    print(f"Error initializing Decrypt operator. Please ensure presidio-anonymizer is installed. Error: {e}")
    exit()

def decrypt_value(encrypted_val: str, key: str) -> str:
    """Decrypts a single encrypted value using the Decrypt operator."""
    #print(f"\n--- Attempting decryption for: {encrypted_val[:20]}...")
    try:
        decrypted_value = decryptor.operate(
            text=encrypted_val,
            params={"key": key}
        )
        #print(f"Successfully decrypted value.")
        return decrypted_value
    except Exception as e:
        print(f"!! WARNING: Failed to decrypt {encrypted_val}. Error: {e}")
        return f"[DECRYPTION_FAILED:{encrypted_val}]"

# --- Main Processing ---

# 2. Define the pattern for finding and extracting encrypted values
# This regex looks for any sequence of characters followed by "=tarangenc"
# We use a non-greedy match for the captured group (the encrypted value).
pattern = r"([a-zA-Z0-9+/=]+?)(tarangenc)"

# 3. Find all encrypted values in the next_text
encrypted_matches = re.findall(pattern, next_text)
#print(f"\nFound {len(encrypted_matches)} placeholder values to decrypt.")

# Dictionary to store {encrypted_value: decrypted_value}
decryption_map = {}
all_decrypted_values = []

# 4. Iterate through matches, decrypt, and populate the map
for encrypted_segment, _ in encrypted_matches:
    # We only care about the encrypted segment itself
    encrypted_value = encrypted_segment
    
    if encrypted_value not in decryption_map:
        # Decrypt the value only if we haven't done it before
        decrypted = decrypt_value(encrypted_value, crypto_key)
        decryption_map[encrypted_value] = decrypted
        all_decrypted_values.append(decrypted)

# 5. Rebuild the final string by replacing all placeholders
next_text_decrypted = next_text

# Use a replacement loop to ensure all instances are replaced
for encrypted_value, decrypted_value in decryption_map.items():
    # The pattern to find is the encrypted value followed by the exact placeholder text
    placeholder_pattern = re.escape(encrypted_value) + r"\s*tarangenc"
    # The replacement string uses the decrypted value
    replacement_string = decrypted_value
    
    # Replace all occurrences
    next_text_decrypted = re.sub(placeholder_pattern, replacement_string, next_text_decrypted)


# --- Output ---
print("---------------- Result from LLM that may contain decrypted PII  ----------------------------------")
print(next_text_decrypted)

#Example of creating a JSON summary of all gathered values (optional)
#summary = {
#    "original_text": next_text,
#    "decryption_key": crypto_key,
#    "decryption_map": decryption_map,
#    "next_text_decrypted": next_text_decrypted
#}
# print("\nSummary JSON:")
#print(json.dumps(summary, indent=2))
