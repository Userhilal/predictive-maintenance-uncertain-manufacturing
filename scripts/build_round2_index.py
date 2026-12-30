"""New INT8 runtime index; historical indexes and workers are not overwritten."""
from pathlib import Path

from scripts.build_multilingual_index import main
from src.rag.round2 import Round2Client

if __name__ == "__main__":
    main(client_factory=lambda timeout: Round2Client(timeout, quantized=True),
         worker_file=Path(__file__).resolve().parents[1] / "src/rag/embedding_worker_v2.py")
