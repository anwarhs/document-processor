Create environment
python -m venv .venv
ex: C:\Dev\Projects\Python\document-processor> python -m venv .venv

Activate your environment
.venv\Scripts\activate.bat

UV install
https://docs.astral.sh/uv/getting-started/installation/
powershell
PS> powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex" 
To enable shell autocompletion for uv commands,
if (!(Test-Path -Path $PROFILE)) {
  New-Item -ItemType File -Path $PROFILE -Force
}
Add-Content -Path $PROFILE -Value '(& uv generate-shell-completion powershell) | Out-String | Invoke-Expression'

Ruff install
https://medium.com/@amjadraza24/ruff-tutorial-a-complete-guide-for-python-developers-1aa62272596d

uv tool install ruff@latest

Windows PowerShell. Run powershell -c "irm https://astral.sh/ruff/install.ps1 | iex"

• Check your installation. Run ruff --version in your terminal to confirm it is in your PATH.
• Lint your code. Run ruff check in your project directory to find issues, or ruff check --fix to automatically resolve them.
• Format your code. Run ruff format to format your Python files.


Linting (Checking for errors)

• Current directory: ruff check (or ruff check .)
• Specific directory: ruff check path/to/dir/
• Auto-fix issues: ruff check --fix

Formatting (Styling code)

• Current directory: ruff format (or ruff format .)
• Specific directory: ruff format path/to/dir/
• Preview changes without modifying files: ruff format --check

Format all files
(.venv) PS C:\Dev\Projects\Python\document-processor> ruff format . 