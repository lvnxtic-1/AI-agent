"""
Download Ollama Installer
=========================
Downloads the latest Ollama setup for Windows.
"""
import requests
import os

url = "https://ollama.com/download/OllamaSetup.exe"
download_path = os.path.join(os.environ["USERPROFILE"], "Downloads", "OllamaSetup.exe")

print(f"⬇️  Downloading Ollama installer from {url}...")
print(f"   Saving to: {download_path}")

resp = requests.get(url, stream=True, timeout=60)
total_size = int(resp.headers.get("content-length", 0))
downloaded = 0

with open(download_path, "wb") as f:
    for chunk in resp.iter_content(chunk_size=8192):
        f.write(chunk)
        downloaded += len(chunk)
        if total_size > 0:
            pct = downloaded / total_size * 100
            print(f"\r   Progress: {pct:.1f}% ({downloaded / 1024 / 1024:.1f} MB)", end="")

print(f"\n✅ Download complete! Saved to: {download_path}")
print(f"   Size: {os.path.getsize(download_path) / 1024 / 1024:.1f} MB")
print()
print("📋 NEXT STEPS (run these in a terminal):")
print(f"   1. Run the installer: {download_path}")
print("   2. After installation, open a new terminal and run: ollama pull llama3.2")
print("   3. Then launch Steve's practice mode again")

