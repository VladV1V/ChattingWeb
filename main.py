import os
import subprocess
import sys

# Used in my previous Django lab, useful for testing in IDE
def main():
    # Path to the virtual environment
    venv_path = os.path.join(os.path.dirname(__file__), "venv")

    python_exec = os.path.join(venv_path, "bin", "python")

    if not os.path.exists(python_exec):
        sys.exit("Virtual environment not found at: " + python_exec)

    # Command to run the Django server
    cmd = [python_exec, "manage.py", "runserver", "0.0.0.0:8001"]

    try:
        subprocess.check_call(cmd)
    except subprocess.CalledProcessError as e:
        sys.exit(e.returncode)


if __name__ == "__main__":
    main()