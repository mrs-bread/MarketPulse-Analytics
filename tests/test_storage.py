from datetime import datetime, timezone

from storage import ObjectStorage


storage = ObjectStorage()

key = "tests/connection_test.json"

data = {
    "project": "MarketPulse Analytics",
    "platform": "Cloud.ru Evolution",
    "service": "Object Storage",
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "status": "success"
}

print("=" * 55)
print("MARKETPULSE - OBJECT STORAGE CONNECTION TEST")
print("=" * 55)

print(f"\nBucket: {storage.bucket}")

storage.upload_json(key, data)
print("[OK] JSON uploaded successfully")

received = storage.download_json(key)
assert received == data
print("[OK] JSON downloaded and validated")

objects = storage.list_objects(prefix="tests/")

assert any(obj["Key"] == key for obj in objects)

print("[OK] Bucket objects listed successfully")

print("\nObjects:")

for obj in objects:
    print(f"  {obj['Key']} | {obj['Size']} bytes")

print("\nReceived data:")
for name, value in received.items():
    print(f"  {name}: {value}")

print("\n" + "=" * 55)
print("ALL STORAGE TESTS PASSED")
print("=" * 55)
