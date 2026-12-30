from pathlib import Path

from src.cli import main


def test_export_demo_cli(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    data = tmp_path / "demo" / "data"
    assert (
        main(
            [
                "export-demo",
                "--seed",
                "42",
                "--assets-dir",
                str(assets),
                "--data-dir",
                str(data),
            ]
        )
        == 0
    )
    assert (data / "scenario_summary.json").exists()
