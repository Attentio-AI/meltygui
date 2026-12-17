"""Open a file at a line in IntelliJ: the native editor's Ctrl+Shift+B (`editor/lookup.external`)."""
import os
import subprocess
from typing import Optional


def find_intellij_executable() -> Optional[str]:
    """
    Find IntelliJ executable, handling version-specific installations.

    Returns:
        Path to IntelliJ executable, or None if not found
    """
    import glob

    # Common installation patterns
    search_patterns = []

    if os.name == 'nt':  # Windows
        search_patterns = [
            r'C:\Program Files\JetBrains\IntelliJ IDEA*\bin\idea64.exe',
            r'C:\Program Files (x86)\JetBrains\IntelliJ IDEA*\bin\idea.exe',
            r'C:\Program Files\JetBrains\IntelliJ IDEA Community Edition*\bin\idea64.exe',
        ]
    elif os.name == 'posix':  # Linux/macOS
        search_patterns = [
            # Linux patterns
            '/opt/idea-*/bin/idea.sh',
            '/opt/intellij-idea-*/bin/idea.sh',
            '/usr/local/idea-*/bin/idea.sh',
            '/home/*/idea-*/bin/idea.sh',
            '/home/*/.local/share/JetBrains/Toolbox/apps/IDEA-U/ch-*/*/bin/idea.sh',
            '/home/*/.local/share/JetBrains/Toolbox/apps/IDEA-C/ch-*/*/bin/idea.sh',
            # Snap installations
            '/snap/intellij-idea-ultimate/current/bin/idea.sh',
            '/snap/intellij-idea-community/current/bin/idea.sh',
        ]

        if os.uname().sysname == 'Darwin':  # macOS
            search_patterns.extend([
                '/Applications/IntelliJ IDEA.app/Contents/MacOS/idea',
                '/Applications/IntelliJ IDEA CE.app/Contents/MacOS/idea',
                '/Users/*/Applications/IntelliJ IDEA.app/Contents/MacOS/idea',
                '/Applications/JetBrains Toolbox/IntelliJ IDEA.app/Contents/MacOS/idea',
            ])

    # PATH first: the version the desktop actually uses (`idea.sh`), which
    # beats guessing among sibling installs (`/opt/idea-*_old` sorts LAST
    # and won the "newest" pick below).
    import shutil
    for name in ('idea.sh', 'idea'):
        found = shutil.which(name)
        if found:
            return found

    # Search for IntelliJ in common locations
    for pattern in search_patterns:
        matches = [m for m in glob.glob(pattern) if not m.split('/bin/')[0].endswith('_old')]
        if matches:
            # Return the latest version if multiple found
            return max(matches)

    # Check environment variable
    intellij_home = os.environ.get('INTELLIJ_HOME')
    if intellij_home:
        idea_path = os.path.join(intellij_home, 'bin', 'idea.sh' if os.name == 'posix' else 'idea64.exe')
        if os.path.exists(idea_path):
            return idea_path

    return None


def open_in_intellij(file_path, line_number=None):
    # Use absolute path

    idea_path = find_intellij_executable()

    # Check if file exists
    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return

    from meltygui.core.runtime.paths import application_root
    project_root = str(application_root())

    if line_number:
        # Open project, then file with line number
        cmd = [f'{idea_path}', project_root, '--line', str(line_number), file_path]
    else:
        cmd = [f'{idea_path}', project_root, file_path]

    if idea_path is None:
        print("IntelliJ executable not found (set INTELLIJ_HOME)")
        return
    # Full-path executable + close_fds=False keeps this on posix_spawn - a
    # fork() of the studio deadlocks (see CL-MDE.md, "never fork the studio").
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   close_fds=False)
