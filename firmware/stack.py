"""Measure the 8051 stack under periodic Timer 1 interrupts."""

import re

from simulator import simulate


def measure_stack(memory, start, stop, init):
    # Use external counter mode so only the scripted TF1 events raise IRQs.
    # Start with one pending, including for scenarios shorter than 1000 steps.
    # Leave EA under firmware control (batch export masks interrupts).
    # Trap at the endpoint so remaining script lines cannot enter the updater.
    memory[stop:stop + 2] = b"\x80\xfe"
    commands = f"""set mem sfr 0x81 125
fill xram 0 0xfff 0
fill iram 0 0x7c 0
{init}
set mem sfr 0x89 0x50
set mem sfr 0xa8 0x88
pc {start:#x}
break {stop:#x}
commands 1 state
"""
    log = simulate(memory, commands + "set mem bits 0x8f 1\nstep 1000\n" * 100)
    # uCsim tracks every SP change internally, including transient peaks
    # inside a call or interrupt. Read the first endpoint's state only.
    state = log.split("Simulation: stopped", 1)[0]
    assert f"CPU state= OK PC= 0x{stop:06x}" in state, log[-1000:]
    assert re.search(r"Time in isr = .*\([1-9]\d* clks\)", state), state[-1000:]
    peak = re.search(r"Most value of stack pointer= (0x[0-9a-f]+)", state)
    assert peak, state[-1000:]
    return int(peak[1], 16)
