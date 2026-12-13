# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html
import os
import sys
from unittest import mock

MOCK_MODULES = [
    "avl",
    "cocotb", "cocotb.utils", "cocotb.simulator", "cocotb.triggers", "cocotb.clock",
    "cocotb.handle", "cocotb.binary", "cocotb.decorators", "cocotb.result", "cocotb.regression"
]
for mod_name in MOCK_MODULES:
    sys.modules[mod_name] = mock.MagicMock()

# autodoc skips a class derived from a mock, so the avl classes that _rvfi derives from are given as real classes
class _Component:
    def __init__(self, *args, **kwargs):
        pass

sys.modules["avl"].Component = sys.modules["avl"].Monitor = _Component

sys.path.insert(0, os.path.abspath('../../avl_riscv_coverage'))

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = 'avl-riscv-coverage'
copyright = '2026, apheleia'
author = 'apheleia'
release = '1.0.0'

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.napoleon',
    'sphinx.ext.viewcode',
    'sphinx.ext.graphviz',
    'sphinx.ext.inheritance_diagram',
    'sphinx.ext.autosummary'
]

templates_path = ['_templates']
exclude_patterns = []

autodoc_default_options = {
    'members': True,
    'member-order': 'bysource',
    'special-members': '__init__',
    'private-members': False,
    'undoc-members': True,
    'exclude-members': '__weakref__'
}

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

graphviz_output_format = 'svg'
html_theme = 'sphinx_rtd_theme'

# -- Options for LaTeX (PDF) output -------------------------------------------
latex_elements = {
    # Paper size
    'papersize': 'a4paper',

    # Font size
    'pointsize': '11pt',

    # Additional LaTeX preamble
    'preamble': r'''
\usepackage{amsmath}
\usepackage{amssymb}
''',

    # Figure alignment
    'figure_align': 'H',
}

# Name of the master document
master_doc = 'index'
