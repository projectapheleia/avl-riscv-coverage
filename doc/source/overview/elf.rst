Elf File
========

After parsing the list of all instruction encodings the provided elf file is parsed (:any:`_elf.parse_elf`) to generate the dictionary of \
the specific instructions compiled for this application. The elf file is read directly, so no RISCV toolchain is required.

Header and Attributes
---------------------

From the elf file the header and attribute sections are read. This provides details of:

1. The machine type - this must match RISCV, otherwise an error is generated.
2. The base and extensions provided to the compiler (Tag_RISCV_arch of the .riscv.attributes section).

As mentioned previously, the base and extensions are used to prune the dict of available instruction encodings. This is done before the \
instructions are decoded.

Details of supported base and extensions (with versions) are available in :any:`_elf.EXTENSIONS`. Names are upper case, and extensions which \
are implied or were added with --extensions have no version.

Instructions
------------

All instructions (:any:`_instr.Instruction`), indexed by program counter are extracted into :any:`_elf.INSTRUCTIONS`.

Instructions are read from the executable sections. Data placed among the code (literal pools, jump tables) is skipped where the toolchain \
has marked it with mapping symbols ($d). Anything which is not an instruction of the ISA is kept with the mnemonic None. An encoding longer \
than 32 bits is of no standard extension, and is read as one of 32 bits : all ones is an illegal instruction.

What is executed in an executable section (:any:`_elf.EXECUTABLE`) where no instruction was read is traced from the encoding the trace gives : \
an illegal instruction written as data (.word), or the middle of an instruction.

This class provides the details of the pc, instruction encoding, operand values and previous / next instruction in programmatic order.

This effectively provides a doubly linked list allowing the user to traverse forwards and backwards across the application.

This is useful when needing the context of a given instruction for example:

1. Is a compressed instruction half or word aligned?
2. Would a jump have been followed by a given instruction?

.. graphviz::

   digraph DLL {
     rankdir=LR;
     node [shape=record];

     /* List nodes */
     n1 [label="1st in program"];
     n2 [label="2nd in program"];
     n3 [label="3rd in program"];

     n1 -> n2 [label="next"];
     n2 -> n3 [label="next"];

     n2 -> n1 [label="prev"];
     n3 -> n2 [label="prev"];
   }
