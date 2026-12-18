Report
======

The coverage is written to ``<output>/coverage.json`` in the format of avl-core, one row for each bin.

With ``--html`` a report is written to ``<output>/html/index.html``. It is a single file, which can be opened directly or
sent to someone else, and carries the Apheleia logo and colours of the avl-core reports.

Hierarchy
---------

The name of a covergroup is its place in the hierarchy of the coverage, levels separated by ``/``:

.. code-block:: text

    ISA/M/division/div

The report shows the covergroups as the tree their names describe : the ISA, an extension, a section of its chapter of the
specification, an instruction.

- The tree on the left has every level, with its coverage: the bins covered of all the bins beneath it. It can be filtered by name.
- Selecting a level shows the levels beneath it, each with its coverage, so the least covered part of anything is one click away.
- Selecting a covergroup shows a table of its coverpoints, then for each coverpoint a table of its bins with the number of times each
  was hit as a bar chart.
- *Only what is not covered* leaves out everything which is complete, at every level: what remains is the work left to do.
- The address of the page records what is selected, so a link can be sent to one level or covergroup.

Descriptions
------------

Every level, covergroup and coverpoint of the report says what it is for:

- beneath the heading of whatever is selected, in full;
- as a second line in the tables of levels and coverpoints, with the whole of it shown on hovering over the row;
- on hovering over a row of the tree.

A covergroup of one instruction starts with what the instruction does (*Divide rs1 by rs2, signed, rounding towards zero*), then
what is covered of it and the section of the specification it comes from.

The descriptions are not written for the report. They are those of the documentation of each coverage package - the plan of the
coverage (:doc:`../coverage/isa_plan`) - so the report, the plan and the code say the same thing. They are written to
``<output>/coverage.descriptions`` beside the coverage, and a report of several tests reads ``<name>.descriptions`` beside
each ``<name>.json``; a file with none beside it is reported without descriptions. :doc:`../packages/packages` says how the
coverage of a user's package is described.

Coverage added with ``--packages`` is part of the same tree. Name its covergroups with the level they belong under
(``pipeline/forwarding/...``); a name without a ``/`` is a covergroup at the top.

Exclusions
----------

The bins excluded with ``--exclude`` (:doc:`exclusions`) are not counted. Each covergroup lists those it excluded after its
coverpoints, with the reason each is excluded and its hits, and every level says how many it excluded. A bin which was
excluded but hit is shown in the colour of a warning : the exclusion is to be looked at again.

Several Tests
-------------

``avl-riscv-coverage-report`` writes the same report for any coverage.json files, or directories of them:

.. code-block:: bash

    avl-riscv-coverage-report regression/*/coverage.json --output html --title "Regression"

With more than one file the report is of all of them merged, and each test can be chosen on its own at the top of the page.

``--exclude`` leaves bins out of the files reported, with those of the ``<name>.excluded`` beside each. A bin excluded from
one test is excluded from all of them.

The files are those of avl-core, and its own tools still read them. ``avl-coverage-analysis --merge --rank`` ranks tests
by what each adds; its report lists the covergroups without the hierarchy.

.. code-block:: python

    from avl_riscv_coverage import write_report

    write_report([("smoke", "smoke/coverage.json"), ("random", "random/coverage.json")], "html", "Regression")
