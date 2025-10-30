import os
import tempfile
import random
import time
import torch
import multiprocessing as mp
from torch.utils.data import Dataset, DataLoader

# Make the start method explicit (Linux default is "fork", macOS is "spawn").
try:
    mp.set_start_method("spawn", force=True)
except RuntimeError:
    pass

# ---- Tunables that ensure >1024 FDs per worker ----
K_OPEN_PER_SAMPLE = 8       # open this many files per sample
PREFETCH_FACTOR   = 8       # DataLoader prefetches this many batches per worker
BATCH_SIZE        = 16      # samples per batch
NUM_WORKERS       = 1       # even 1 worker will exceed 1024 FDs with the above
N_FILES           = 20000   # number of tiny files to create

# Sanity: K * P * B ~= FDs held per worker (ignoring overhead)
assert K_OPEN_PER_SAMPLE * PREFETCH_FACTOR * BATCH_SIZE >= 1024, "Increase K/PREFETCH/BATCH"

TMP = tempfile.mkdtemp(prefix="emfile1024_")
print(f"[prep] creating {N_FILES} tiny files in {TMP} ...")
for i in range(N_FILES):
    with open(os.path.join(TMP, f"{i:06d}.bin"), "wb") as f:
        f.write(b"x")

def fd_count() -> int:
    # Works on Linux; lets us *see* the growth. Not used on macOS.
    try:
        return len(os.listdir("/proc/self/fd"))
    except FileNotFoundError:
        return -1

class ManyOpensDataset(Dataset):
    """
    Each item opens K distinct files and *keeps them open* (leaks) to drive up FD usage.
    """
    def __init__(self, root, k_open):
        self.paths = [os.path.join(root, p) for p in os.listdir(root)]
        random.shuffle(self.paths)
        self.k = k_open
        self._leaks = []  # keep refs so FDs stay open

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, idx):
        # Choose k files (round-robin to avoid running out)
        base = idx * self.k
        for j in range(self.k):
            p = self.paths[(base + j) % len(self.paths)]
            f = open(p, "rb")     # <-- FD allocated
            self._leaks.append(f) # keep handle alive
            _ = f.read(1)         # touch it
        # tiny tensor payload
        return torch.tensor([idx], dtype=torch.int64)

def _worker_init(_):
    # Optional: print per-worker starting FD count
    c = fd_count()
    if c != -1:
        print(f"[worker init] pid={os.getpid()} starting fd_count={c}", flush=True)

ds = ManyOpensDataset(TMP, K_OPEN_PER_SAMPLE)
dl = DataLoader(
    ds,
    batch_size=BATCH_SIZE,
    num_workers=NUM_WORKERS,
    persistent_workers=True,         # keep workers (and their FDs) alive
    prefetch_factor=PREFETCH_FACTOR, # multiplies concurrent opens
    worker_init_fn=_worker_init,
    pin_memory=False,
)

print(f"[run] Expect EMFILE when worker holds ~{K_OPEN_PER_SAMPLE*PREFETCH_FACTOR*BATCH_SIZE} FDs")
print(f"[run] num_workers={NUM_WORKERS}, batch_size={BATCH_SIZE}, prefetch_factor={PREFETCH_FACTOR}, k={K_OPEN_PER_SAMPLE}")

try:
    for step, batch in enumerate(dl):
        if step % 5 == 0:
            c = fd_count()
            if c != -1:
                print(f"[main] step={step} main fd_count={c}")
        # brief sleep so workers prefetch aggressively
        time.sleep(0.01)
except OSError as e:
    # This is what we want to see:
    # [Errno 24] Too many open files
    print("Caught OSError:", e)
    raise
except Exception as e:
    print("Caught Exception:", type(e).__name__, e)
    # raise 
finally:
    print("[cleanup] (Temp dir left for inspection):", TMP)
