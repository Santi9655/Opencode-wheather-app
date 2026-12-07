"""PyInstaller entry point for the weather CLI.

Referenced only by .github/workflows/release.yml; not part of the package.
"""

from weather import main

if __name__ == "__main__":
    main()
