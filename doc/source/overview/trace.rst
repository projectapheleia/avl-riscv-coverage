Trace File : SPIKE and QEMU
===========================

The trace is the log of a simulator: `spike <https://github.com/riscv-software-src/riscv-isa-sim>`_ or `QEMU <https://www.qemu.org>`_. \
Which of the two wrote a log is told from the log, or given with ``--simulator``.

Only the reading of a log is particular to its simulator (:any:`_spike.parse_spike_log`, :any:`_qemu.parse_qemu_log`). What a log says - \
an instruction is about to be executed, it completed and wrote these registers, it raised an exception, an interrupt was taken - is given to \
a :any:`_tracer.Tracer`, which the simulators share. It follows the registers, CSRs, privilege mode and memory of each core and builds the trace, \
so the trace of a program, and its coverage, is the same from either simulator wherever the two execute the program the same way.

A testbench which simulates the RTL of a core gives the tracer what the core reports on its RVFI instead : see :doc:`testbench`.

.. graphviz::

   digraph Parsers {
     rankdir=LR;
     node [shape=box];

     spike [label="spike log"];
     qemu [label="QEMU log"];
     ps [label="parse_spike_log"];
     pq [label="parse_qemu_log"];
     tracer [label="Tracer"];
     trace [label="TRACE"];

     spike -> ps -> tracer;
     qemu -> pq -> tracer;
     tracer -> trace;
   }

.. _trace-spike:

SPIKE
-----

.. code-block:: bash

    spike -l --log-commits --log=test.log --isa=rv64gc test.elf

``-l`` logs the address and encoding of each instruction about to be executed. This is all that is needed for the coverage of instructions \
and their operands.

``--log-commits`` adds what each instruction did, and is needed for the coverage of values, modes and exceptions:

.. code-block:: text

    core   0: 0x0000000080000080 (0x02b54633) div     a2, a0, a1
    core   0: 3 0x0000000080000080 (0x02b54633) x12 0xfffffffffffffffd
    core   0: 0x00000000800003ae (0x00151583) lh      a1, 1(a0)
    core   0: exception trap_load_address_misaligned, epc 0x00000000800003ae
    core   0:           tval 0x0000000080002001

- the privilege mode the instruction was executed in (3 : M, 1 : S, 0 : U)
- the registers and CSRs it wrote, and the memory it accessed. The values of its source registers are followed from the writes of the \
  instructions before it
- an instruction which trapped has an exception in place of a commit

A log of commits alone (``--log-commits`` without ``-l``) is also accepted, but has no record of the instructions which trapped.

Only instructions executed from the elf file are traced, so the boot rom of the simulator is ignored. If the encoding in the trace is not that \
of the elf file (self modifying code) the encoding of the trace is used. So it is where the elf file has no instruction at an address of \
its code: an illegal instruction written as data (.word) is traced, with the exception it raised.

.. _trace-qemu:

QEMU
----

.. code-block:: bash

    qemu-system-riscv64 -M spike -cpu rv64,h=false -nographic -bios test.elf \
        -accel tcg,one-insn-per-tb=on -d exec,cpu,fpu,int,nochain -D test.log

QEMU logs the translation blocks it executes, so is run with one instruction to a block (``one-insn-per-tb=on``) which is not chained to \
the next (``nochain``): a log of longer blocks is refused. The spike machine of QEMU (``-M spike``) has the memory map and the host interface (tohost) of spike, so runs an elf \
written for spike.

``-d exec,int`` logs the hart and address of each instruction about to be executed, and each trap taken. This is all that is needed for \
the coverage of instructions and their operands.

``cpu`` adds the privilege mode, the integer registers and the CSRs before each instruction, and ``fpu`` the floating point registers and \
fcsr. They are needed for the coverage of values, modes and exceptions:

.. code-block:: text

    Trace 0: 0x126e04180 [001411ad/0000000080000080/02c24003/ff020201]
     priv          M
     pc            0000000080000080
     mstatus       0000000a00006000
     ...
     x8/s0    0000000080002110 x9/s1    0000000080002130 x10/a0   7fffffffffffffff x11/a1   7fffffffffffffff
     ...
    riscv_cpu_do_interrupt: hart:0, async:0, cause:0000000000000004, epc:0x800003ae, tval:0x0000000080002001, desc=misaligned_load

QEMU logs less of what an instruction did than spike, so some of it is worked out:

- the encoding of an instruction is read from the memory of the elf file, as the stores of the program have changed it, at the \
  address it is executed from: this is the wrong encoding for code which is not executed from the address it is loaded at
- an instruction wrote a register if its value is not what it was before the next instruction of the hart, or the register is the \
  destination of the instruction. The same of a CSR, and the CSR a CSR instruction names
- the address of a load or store is that of the base register and offset of the instruction, and the value stored that of its source \
  register (a floating point register needs ``fpu``), or what an atomic instruction makes of it

What cannot be worked out is not traced:

- the memory accesses of vector, stack (cm.push, cm.pop, cm.popret, cm.popretz) and cache block (cbo.zero) instructions, and of \
  one wider than an integer register (flq, fsq, amocas.q, and amocas.d in RV32)
- the vector registers: QEMU logs them (``-d vpu``), but they are not read
- a CSR which QEMU does not log (the vector CSRs, mvip ...). The counters, the pending interrupts and seed change without being written, so \
  are only a write of the CSR instruction which names them, with the value it asked for. seed does not keep what is written: \
  it is traced with the value the instruction read, and not at all if that is discarded (to x0)
- what the instruction before an interrupt, or before a fetch which raised an exception, wrote to the CSRs a trap changes (mstatus, \
  mepc, mcause, mtval and those of the other modes): the registers are next logged after the trap. A CSR instruction which names one \
  is traced with the value it asked for, not as the CSR legalised it (of mstatus, only the fields a trap writes are as asked for), \
  and a trap return with the mstatus the specification gives it
- what the last instruction of a hart in the log wrote: nothing follows it

With virtualisation on (``V``, the hypervisor extension) QEMU logs the CSRs of the virtual supervisor under the names of the supervisor \
CSRs they take the place of, and the supervisor fields of mstatus are those of the guest. They are traced as the vs CSRs they are. \
The supervisor CSRs of the host are not logged in the guest, and are taken to be as they were when virtualisation was last off.

A register or CSR which an instruction wrote with the value it already held is only found if it is the destination of the instruction, \
the CSR a CSR instruction names or the mstatus of a trap return. A store-conditional whose result is discarded (to x0) is taken to have stored.

The register log needs the privilege mode (``priv``), which QEMU 11 logs. It is some 8K bytes for each instruction: \
``-dfilter 0x80000000..0x8fffffff`` keeps the log to a range of addresses, which can leave out what runs before the program \
(a boot rom, firmware) but nothing the program then calls. With more than one hart QEMU must run the harts in turn (``-accel tcg,one-insn-per-tb=on,thread=single``): otherwise what the harts \
log is mixed together. The harts are not run for the same time in every run, so a program of more than one hart does not \
always execute the same instructions.

Differences between the simulators
----------------------------------

What is collected from an elf and its log does not depend on the simulator which wrote the log: an instruction which both simulators \
execute the same way has the same trace element, but for what is listed above as not traced. That is not to say the two logs of an elf give the same \
coverage. The parsers do not make the simulators the same processor, and the coverage differs where they do:

- spike traps a misaligned load or store. QEMU makes the access
- spike raises a page fault for an access to a page which is not accessed, or a store to one which is not dirty. QEMU sets the bit
- a double precision floating point register which has not been written is zero to QEMU, and a NaN to spike: what is computed from \
  it is not the same
- QEMU has the hypervisor extension unless its cpu is given without (``-cpu rv64,h=false``), which changes the bits of mideleg \
  that can be written
- on the spike machine of QEMU, time is not a CSR (rdtime is an illegal instruction), misa cannot be written and there are fewer \
  performance counters
- spike does not wait at a wfi. QEMU waits for an interrupt, for ever if there is none to come
- spike looks for an interrupt before a CSR instruction, a trap or a trap return, and otherwise only every few thousand instructions: \
  one made pending by a store is taken some instructions later. It logs the instruction the interrupt is taken in place of before \
  the interrupt; that instruction was not executed, and is not traced until it is
- spike stops when it next looks at tohost, some thousands of instructions after the write which ends the test. QEMU stops at the write, or a few \
  instructions later
- the registers the boot rom leaves (a1, the address of the device tree, and a2) are not the same

The qemu_spike example checks the collection. It runs three tests on both simulators, and every bin which is hit must be hit the same number of \
times from the two logs. The bins which are not compared are named, each with its reason: those the simulators above account for.

Trace
-----

After parsing (:any:`_simulators.parse_trace`) a doubly-linked-list of all instructions observed in the given application is available (:any:`_trace.TRACE`) for \
each processor ID.

.. graphviz::

   digraph DLL {
     rankdir=LR;
     node [shape=record];

     /* List nodes */
     n1 [label="1st Executed"];
     n2 [label="2nd Executed"];
     n3 [label="3rd Executed"];

     n1 -> n2 [label="next"];
     n2 -> n3 [label="next"];

     n2 -> n1 [label="prev"];
     n3 -> n2 [label="prev"];
   }

Trace Object
------------

The :any:`_trace.Trace` class is a linked list element that contains all information regarding the current, \
previous, and next executed instruction.

With the commit log of spike, or the register log of QEMU, it also holds what the instruction did:

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Attribute
     - Value
   * - mode
     - Privilege mode the instruction was executed in: 'M', 'S' or 'U'
   * - committed
     - True if the instruction completed, False if it trapped
   * - trap, tval
     - The exception raised ('illegal_instruction', 'load_page_fault' ...) and its trap value
   * - traps
     - The traps taken since the instruction traced before, as (interrupt, code, mode): (False, 2, 'M') an illegal
       instruction taken to machine mode, (True, 7, 'M') a machine timer interrupt. Usually one, on the first instruction
       of a handler
   * - state
     - The CSRs as they were last written, before the instruction, by name. Only those the trace has seen written
   * - src
     - Value of each source register operand before the instruction, by operand name
   * - dst
     - Value written to each destination register operand, by operand name
   * - writes
     - Every register written, by register ('x5', 'f10')
   * - mem
     - Memory accesses, as (address, data, size). Data and size are None for a load
   * - accesses
     - How each access to memory was translated and protected (:any:`Access`): the fetch of the instruction, then its loads
       and stores, including one which raised a page or access fault. Worked out from the CSRs and the contents of memory -
       see :doc:`../coverage/memory_plan`
   * - csr
     - CSRs written, by name
   * - frm, fflags
     - Rounding mode held in frm before the instruction; accrued exception flags it newly set
   * - changes, csr_changes
     - Registers ('x5', 'f10') and CSRs (by name) whose value the instruction changed. One written with the value it already
       held is not one. Registers are followed from reset
   * - stored
     - True if the instruction changed the contents of memory, which are followed from those of the elf file

Without the commit log or register log these are None or empty.

By having reference to the previous and next instruction the user can inspect the application for sequences, for example:

1. A register dependency between a 2 subsequent instructions
2. The distance between a branch / jump instruction and its destination
