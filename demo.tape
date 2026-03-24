# VHS demo tape for MultiClaude README GIF
# Install VHS: brew install charmbracelet/tap/vhs
# Run: vhs demo.tape

Output demo.gif
Output demo.mp4

Set Shell zsh
Set Theme "Monokai Extended"
Set FontFamily "JetBrains Mono"
Set FontSize 16
Set Width 900
Set Height 600
Set Padding 20
Set Framerate 30

# Start clean
Type "multiclaude"
Sleep 500ms
Enter
Sleep 3s

# Let it breathe — this is the money shot for the README
Sleep 2s

# Show JSON output
Type "multiclaude --json | head -20"
Sleep 500ms
Enter
Sleep 2s

# Show share export
Type "multiclaude --share"
Sleep 500ms
Enter
Sleep 3s

Sleep 1s
