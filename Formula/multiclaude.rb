class Multiclaude < Formula
  include Language::Python::Virtualenv

  desc "See how much your AI coding really costs"
  homepage "https://github.com/user/multiclaude"
  url "https://files.pythonhosted.org/packages/source/m/multiclaude/multiclaude-0.1.0.tar.gz"
  sha256 "PLACEHOLDER"
  license "MIT"

  depends_on "python@3.13"

  # Dependencies will be added when published to PyPI
  # For now, install via pipx:
  #   pipx install multiclaude

  def install
    virtualenv_install_with_resources
  end

  test do
    # Just verify it runs without crashing
    assert_match "MultiClaude", shell_output("#{bin}/multiclaude --help")
  end
end
