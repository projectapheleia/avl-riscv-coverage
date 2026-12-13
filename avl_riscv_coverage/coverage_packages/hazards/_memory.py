"""
Memory Hazards
==============

An instruction accesses memory which the instruction executed before it accessed, at least one of
them writing it : the dependencies a store buffer, or a load issued before an earlier store has
finished, has to get right.

Specification
-------------

As for the registers, the specification defines no hazard : a load always reads what the store
before it wrote. The accesses are those of

- Unprivileged ISA, *RV32I Base Integer Instruction Set* : *Load and Store Instructions*
- Unprivileged ISA, *"F" Extension for Single-Precision Floating-Point* : *Single-Precision Load
  and Store Instructions*, and those of the other floating point extensions
- Unprivileged ISA, *"A" Extension for Atomic Instructions* : a store-conditional which succeeds
  is a store, a load-reserved a load, and an atomic memory operation both
- Unprivileged ISA, *"C" Extension for Compressed Instructions* : the compressed loads and
  stores

Requires
--------

- An ISA with loads and stores
- The commit log (spike -l --log-commits) : the addresses are not in the instruction log

Coverage
--------

The accesses are compared byte for byte, so a hazard is found whatever the two addresses were
computed from. Two accesses which do not share a byte are not a hazard, and are not counted.

As for the registers, a hazard is only counted if the store which makes it one **changed
memory** : the earlier store where a load follows it, the later store otherwise. A store of the
data memory already holds would hide a mistake. The contents of memory are followed from those of
the elf file through every store of the log (:any:`Trace`, ``stored``).

``Hazards/memory/load_after_store``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A load reads memory which the instruction before it stored. The data may not have reached memory
: it is forwarded from the store, or the load waits.

:Section: *Load and Store Instructions*
:Instructions: A load, load-reserved or atomic memory operation, after a store, successful
               store-conditional or atomic memory operation

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - store
     - All
     - store, float_store, atomic
     - The type of the instruction which stored
   * - load
     - All
     - load, float_load, atomic
     - The type of the instruction which loads
   * - overlap
     - All
     - same, inside, covers, partial
     - How the bytes loaded lie over the bytes stored. same : the same address and size, all of
       the data can be forwarded. inside : the load is smaller and wholly within the store, part
       of the data is forwarded. covers : the load is larger and holds all of the store. partial
       : the load holds some bytes of the store and some which it did not write. In the last two
       the store alone cannot supply the load

``Hazards/memory/store_after_store``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A store writes memory which the instruction before it stored. The later data must be what
remains.

:Section: *Load and Store Instructions*
:Instructions: A store, successful store-conditional or atomic memory operation, after another

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - first
     - All
     - store, float_store, atomic
     - The type of the earlier instruction
   * - second
     - All
     - store, float_store, atomic
     - The type of the later instruction
   * - overlap
     - All
     - same, inside, covers, partial
     - How the bytes of the later store lie over those of the earlier. same and covers : nothing
       of the earlier store remains. inside and partial : some of it does, so two stores cannot
       simply be merged into the later

``Hazards/memory/store_after_load``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A store writes memory which the instruction before it loaded. The load must have the old data,
however soon the store is done.

:Section: *Load and Store Instructions*
:Instructions: A store, successful store-conditional or atomic memory operation, after a load,
               load-reserved or atomic memory operation

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - load
     - All
     - load, float_load, atomic
     - The type of the instruction which loaded
   * - store
     - All
     - store, float_store, atomic
     - The type of the instruction which stores
   * - overlap
     - All
     - same, inside, covers, partial
     - How the bytes stored lie over the bytes loaded

``Hazards/memory/load_after_store_across``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A load reads memory which was stored by the instruction before a discontinuity - a taken branch,
a jump, an instruction which trapped or a trap return - and is itself the first instruction after
it. The store may not have left the pipeline when the first load of the new path is made.

:Section: *Load and Store Instructions*, *Control Transfer Instructions*
:Instructions: A load, load-reserved or atomic memory operation which is the first instruction
               after a discontinuity, and the store, successful store-conditional or atomic
               memory operation before it

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - store
     - All
     - store, float_store, atomic
     - The type of the instruction which stored
   * - load
     - All
     - load, float_load, atomic
     - The type of the instruction which loads
   * - overlap
     - All
     - same, inside, covers, partial
     - How the bytes loaded lie over the bytes stored, as for load_after_store
   * - discontinuity
     - All
     - taken_branch, jump, trap, trap_return
     - What came between the store and the load : a conditional branch which was taken, a jump,
       an instruction which raised an exception (the load is the first instruction of the
       handler) or a trap return

An atomic memory operation both loads and stores, so after a store it is counted in
``load_after_store`` and in ``store_after_store``.

Limits
------

- **Distance.** Only the instruction executed immediately before is considered, and for a load
  the one before a discontinuity.
- **Interrupts.** The first instruction of the handler of an interrupt, or of the exception of
  a fetch, is counted as following the instruction executed before it (:any:`discontinuity`).
- **Instructions which trap.** An access which raised an exception was not made, and is not
  counted.
- **Translation.** The addresses compared are those of the log, which are virtual. Two virtual addresses
  mapped to the same physical memory are not seen to overlap.
- **Other accesses.** The hypervisor loads and stores, the cache block operations and the vector
  loads and stores are not counted.
"""

import avl
from avl_riscv_coverage import COVERPACKAGES, DISCONTINUITIES, ISA, CoverPackage, Trace, describe, discontinuity, instruction_type, memory_used

LOADS = ("load", "float_load", "atomic")
STORES = ("store", "float_store", "atomic")
OVERLAPS = ("same", "inside", "covers", "partial")

# Covergroup -> is the earlier and the later access a store, the coverpoints of the earlier and the later instruction
HAZARDS = {
    "load_after_store": (True, False, "store", "load"),
    "store_after_store": (True, True, "first", "second"),
    "store_after_load": (False, True, "load", "store"),
    "load_after_store_across": (True, False, "store", "load"),
}

# The hazard with the instruction before a discontinuity. The others are with the instruction immediately before
ACROSS = "load_after_store_across"

ABOUT = {
    "load_after_store": "A load reads memory which the instruction executed before it stored. The data is forwarded from the store, or the load waits for it.",
    "store_after_store": "A store writes memory which the instruction executed before it stored. The later data must be what remains.",
    "store_after_load": "A store writes memory which the instruction executed before it loaded. The load must have the old data.",
    "load_after_store_across": "A load is the first instruction after a taken branch, jump, trap or trap return, and reads memory which the instruction "
                               "before that stored.",
}


def overlap(first : tuple[int, int], second : tuple[int, int]) -> str | None:
    """
    How the bytes of an access lie over those of the access before it

    :param first: (address, size) of the earlier access
    :param second: (address, size) of the later access
    :return: same, inside, covers or partial (``OVERLAPS``). None if they share no byte
    """
    (a, m), (b, n) = first, second
    if b + n <= a or a + m <= b:
        return None
    if (a, m) == (b, n):
        return "same"
    if a <= b and b + n <= a + m:
        return "inside"
    return "covers" if b <= a and a + m <= b + n else "partial"


class Memory(CoverPackage):

    def __init__(self) -> None:
        super().__init__("Memory Hazards")

        self.values = {}
        self.cgs = {}

        types = {instruction_type(enc) for enc in ISA.values()}
        loads = [t for t in LOADS if t in types]
        stores = [t for t in STORES if t in types]
        if not loads or not stores:
            return

        describe("Hazards/memory", "An instruction accesses memory which the instruction executed before it accessed, at least one of them writing it. "
                                   "The accesses are compared byte for byte.")

        for name, (first_stores, second_stores, first, second) in HAZARDS.items():
            cg = avl.Covergroup(f"Hazards/memory/{name}", None)
            describe(cg.name, ABOUT[name])

            points = [(first, stores if first_stores else loads), (second, stores if second_stores else loads), ("overlap", OVERLAPS)]
            if name == ACROSS:
                points.append(("discontinuity", DISCONTINUITIES))

            for point, bins in points:
                cp = cg.add_coverpoint(point, lambda point=point, bins=bins: bins.index(self.values[point]) if self.values[point] in bins else None)
                for i, b in enumerate(bins):
                    cp.add_bin(b, i)

            self.cgs[name] = cg

    def sample(self, trace : Trace) -> None:
        if not self.cgs or trace.prev is None or not trace.mem:
            return

        after = memory_used(trace)
        between = discontinuity(trace)

        for name, (first_stores, second_stores, first, second) in HAZARDS.items():
            # The instruction before, or the one before a discontinuity of which this is the first instruction after
            earlier = trace.prev if name != ACROSS else trace.prev.prev if between is not None else None
            if earlier is None or not earlier.mem:
                continue

            # Only a store which changed memory : the earlier if it is loaded, otherwise the later
            if not (trace.stored if second_stores else earlier.stored):
                continue

            # One overlap, the most complete, if an instruction made several accesses of a kind
            overlaps = [overlap(x, y) for x in memory_used(earlier)[first_stores] for y in after[second_stores]]
            found = [o for o in OVERLAPS if o in overlaps]
            if found:
                self.values = {first: instruction_type(earlier.instr.encoding), second: instruction_type(trace.instr.encoding),
                               "overlap": found[0], "discontinuity": between}
                self.cgs[name].sample()


COVERPACKAGES.append(Memory())
