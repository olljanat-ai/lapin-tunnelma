"""Wait until no other session renders: the graphics card must be idle for 20 seconds. Gives up after 30 minutes.

./tools/win/blender.ps1 blender/tools/wait_gpu.py
"""
import re
import subprocess
import sys
import time

begin, idle = time.time(), 0
while idle < 20:
    if time.time() - begin > 1800:
        print("Still busy after 30 minutes")
        sys.exit(1)
    text = subprocess.run(["nvidia-smi"], capture_output=True, text=True, check=True).stdout
    used = int(re.search(r"(\d+)MiB\s*/", text).group(1))
    idle = idle + 4 if used < 60 else 0
    time.sleep(4)
print(f"The graphics card is free, after {time.time() - begin:.0f} s")
