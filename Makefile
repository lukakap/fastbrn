.PHONY: install-local

# do not use python 3.14 for the installing, use any other versions
install-local:
	poetry build && pipx install dist/fastbrn-*.whl

install-local-my:
    poetry build && pipx install dist/fastbrn-*.whl --force --python /opt/homebrew/opt/python@3.13/bin/python3.13
