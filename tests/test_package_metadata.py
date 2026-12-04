from importlib.metadata import metadata

from packaging.requirements import Requirement


def test_package_metadata_requires_patched_pillow_and_supported_python() -> None:
    project = metadata("satypdf")

    assert project["Requires-Python"] == ">=3.11"
    assert "Programming Language :: Python :: 3.10" not in project.get_all("Classifier", [])

    requirements = [Requirement(value) for value in project.get_all("Requires-Dist", [])]
    (pillow,) = [
        requirement for requirement in requirements if requirement.name.lower() == "pillow"
    ]
    assert pillow.marker is None
    assert "13.0.0" in pillow.specifier
    assert "12.3.0" not in pillow.specifier
