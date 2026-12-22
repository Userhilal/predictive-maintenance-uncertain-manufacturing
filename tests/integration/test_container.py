"""The container files must keep the page local and private data out of the image. Docker is not needed here."""
import re

from src.registry import ROOT


def test_only_listed_folders_enter_the_image():
    rules = [line for line in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]
    assert rules[0] == "*"
    allowed = {line[1:] for line in rules if line.startswith("!")}
    assert allowed == {"AI4I_Kaggle_corrected/*.csv", "agent_env/pyproject.toml", "agent_env/uv.lock", "configs", "dashboard", "docs/modeling", "freezes", "rag_env/requirements.txt", "src"}


def test_the_page_stays_on_this_computer_and_the_data_read_only():
    text = (ROOT / "compose.yaml").read_text(encoding="utf-8")
    ports = re.search(r"ports:\n((?:\s+- .*\n)+)", text).group(1).split("\n")[:-1]
    assert ports and all(line.strip().startswith('- "127.0.0.1:') for line in ports)
    assert "- ./data:/app/data:ro" in text and "read_only: true" in text and "no-new-privileges:true" in text
    # Python started as process 1 ignores SIGTERM: Docker then waited ten seconds and killed it.
    assert "stop_signal: SIGINT" in text
    assert not re.search(r"KEY|TOKEN|PASSWORD|SECRET|env_file|privileged", text)


def test_the_image_uses_the_locked_environment_and_an_ordinary_user():
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert f"FROM python:{(ROOT / '.python-version').read_text(encoding='utf-8').strip()}-slim" in text
    assert "uv sync --locked" in text and "\nUSER app\n" in text and text.index("USER app") > text.index("RUN useradd")
