# Examples

Each example compiles a small bare metal program, runs it on spike with instruction logging
and generates coverage from the elf and the log.

## Requirements

- The development build of avl-riscv-coverage (`pip install .[dev]`)
- A RISCV GNU toolchain. The programs are bare metal and link no libraries, so any will do
- [spike](https://github.com/riscv-software-src/riscv-isa-sim)

On macOS, with Homebrew:

```sh
brew install riscv64-elf-gcc
brew tap riscv-software-src/riscv
brew install riscv-isa-sim
```

The toolchain is found on the PATH under any of the usual prefixes (`riscv64-unknown-elf-`,
`riscv64-elf-`, `riscv-none-elf-` ...) and spike as `spike`. To use others:

```sh
make sim RISCV_PREFIX=/opt/riscv/bin/riscv64-unknown-elf- SPIKE=/opt/riscv/bin/spike
```

## Running

```sh
# All examples
make -j 8 sim
make -j 8 clean

# One example
cd basic
make sim
make clean
```

The report is `output/html/index.html` in the example directory.

## Examples

| Example | Shows |
|---|---|
| [basic](basic) | The default flow: an RV64GC C program, the coverage provided with the tool, the html report |
| [rv32](rv32) | An RV32 program. The base is read from the elf; a test which closes the operand coverage of the shifts |
| [extensions](extensions) | Extensions beyond GC (Zba, Zbb, Zbs, Zicond), taken from the architecture the elf was compiled for |
| [privileged](privileged) | Supervisor mode instructions, which an elf does not record, added with `--extensions` |
| [multicore](multicore) | Two harts in one trace |
| [custom_package](custom_package) | Adding coverage with `--packages`: branch outcomes and register dependencies, using the previous and next executed instruction |
| [regression](regression) | Several tests, merged and ranked with `avl-coverage-analysis` |
| [api](api) | Using the library from python, without collecting coverage |

`common` holds what the examples share: the make rules (`common.mk`), the startup code
(`crt0.S`) and the linker script (`link.ld`). A program provides `main`, and returns 0 to pass.
