"""서울시 흡연 부스 입지 선정 파이프라인.

2024년에 QGIS + 스프레드시트로 진행한 분석을,
`python scripts/run_pipeline.py` 한 줄로 전 과정이 실행되도록 정리했습니다.
"""

__version__ = "1.0.0"

from .config import Config, load_config

__all__ = ["Config", "load_config", "__version__"]
