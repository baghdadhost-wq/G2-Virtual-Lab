using System;
using Antmicro.Renode.Peripherals;
using Antmicro.Renode.Peripherals.Bus;
using Antmicro.Renode.Peripherals.CPU;

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    // Isolated RD0..RD4 input-register candidate, not the complete GPIO module.
    // A full register read is only defined when all 32 input bits are known.
    public sealed class G2KnownGpioInputs : IDoubleWordPeripheral, IKnownSize
    {
        private readonly uint[] values = new uint[5];
        private readonly uint[] known = new uint[5];
        public long Size => 20;
        public int RejectedReads { get; private set; }
        public int RejectedWrites { get; private set; }
        public G2KnownGpioInputs() { Reset(); }

        public void Drive(int bank, uint value, uint knownMask)
        {
            if(bank < 0 || bank >= values.Length || (value & ~knownMask) != 0)
                throw new ArgumentException("invalid input state");
            values[bank] = value;
            known[bank] = knownMask;
        }

        public bool IsKnown(int bank)
        {
            return bank >= 0 && bank < known.Length && known[bank] == uint.MaxValue;
        }

        public uint ReadDoubleWord(long offset)
        {
            if(offset < 0 || offset >= Size || (offset & 3) != 0 || !IsKnown((int)(offset / 4)))
            {
                RejectedReads++;
                throw new CpuAbortException("G2 GPIO unknown or unsupported input read");
            }
            return values[(int)(offset / 4)];
        }

        public void WriteDoubleWord(long offset, uint value)
        {
            RejectedWrites++;
            throw new CpuAbortException("G2 GPIO input register write unsupported");
        }

        public void Reset()
        {
            Array.Clear(values, 0, values.Length);
            Array.Clear(known, 0, known.Length);
            RejectedReads = 0;
            RejectedWrites = 0;
        }
    }
}
