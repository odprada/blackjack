from src.game.gui import main
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s"
)

logger = logging.getLogger(__name__)

try:
    main()
except Exception:
    logger.exception("An unexpected error occurred")
    raise