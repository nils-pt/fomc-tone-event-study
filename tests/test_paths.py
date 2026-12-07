from src.paths import PROJECT_ROOT


def test_project_root_is_repo_folder():
    requirements_file = PROJECT_ROOT / "requirements.txt"
    assert requirements_file.is_file()