# Recipe lines which run a command - a make of its own - without mixing its output with that of
# other jobs. Either fails as the command would have.
#
# $(call result,<name>,<word>,<command>)
#   Prints only "<name>: <word>" if the command succeeds. If it fails, "<name>: FAILED" and then all
#   the output of the command, which is held in a temporary file until it ends.
#
# $(call held,<command>)
#   When make runs jobs in parallel (-j, which it passes in MAKEFLAGS : -j8 from GNU make 4, -j
#   from 3.81) the output of the command is held in a temporary file until it ends, then printed
#   whole. Otherwise it is printed as it comes.

result = @out=$$(mktemp) ; { $(3) ; } > "$$out" 2>&1 ; status=$$? ; \
	  if [ $$status = 0 ] ; then echo "$(1): $(2)" ; else { echo "$(1): FAILED" ; cat "$$out" ; } > "$$out.all" ; cat "$$out.all" ; fi ; \
	  rm -f "$$out" "$$out.all" ; exit $$status

held = @case " $$MAKEFLAGS " in \
	  *" -j"*) out=$$(mktemp) ; { $(1) ; } > "$$out" 2>&1 ; status=$$? ; cat "$$out" ; rm -f "$$out" ; exit $$status ;; \
	  *)       $(1) ;; \
	esac
