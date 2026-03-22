"""Script to upload and index runbooks into Azure AI Search."""

import logging
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def main():
    runbook_dir = Path(__file__).parent.parent / "data" / "sample_runbooks"
    if not runbook_dir.exists():
        logger.error("Runbook directory not found: %s", runbook_dir)
        sys.exit(1)

    logger.info("Indexing runbooks from %s", runbook_dir)

    try:
        from core.rag import index_runbooks

        count = index_runbooks(runbook_dir)
        logger.info("Successfully indexed %d runbook chunks", count)
    except FileNotFoundError as e:
        logger.error("File error: %s", e)
        sys.exit(1)
    except Exception as e:
        logger.error("Indexing failed: %s", e)
        logger.info(
            "Make sure Azure resources are provisioned and you're authenticated "
            "(run 'az login' or set AZURE_OPENAI_API_KEY)"
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
