"""Observation-only, conservative FIFO origin audit on pinned stock model.

Count guest reads of non-erased, imported bytes before the first successful
program/erase completion in the process. No payloads, addresses or private
images leave the runtime. No effect on returned values, timing, or storage.
This does not establish application-level semantic consumption.
"""
try:
    from . import lab
except ImportError:
    import lab

# Exact reviewed anchors in the frozen stock controller; each is unique.
PATCHES=(
(b"        private bool Ready=>power.Phase==\"on\" && clock.Enabled && (clock.Selection==7 || clock.Selection==8);",
 b"""        public ulong OriginGuestBytes {get;private set;}
        public ulong OriginNonErasedBytes {get;private set;}
        public ulong OriginGuestWords {get;private set;}
        private bool originMutated;
        private uint originRemaining;
        private bool Ready=>power.Phase=="on" && clock.Enabled && (clock.Selection==7 || clock.Selection==8);"""),
(b"                value=rxWords.Dequeue(); // Unused lanes are model padding, not device bytes.\n                FifoReads++;",
 b"""                value=rxWords.Dequeue(); // Unused lanes are model padding, not device bytes.
                if(command==0x6c && originRemaining!=0)
                {
                    uint lanes=Math.Min(4u,originRemaining);
                    originRemaining-=lanes;
                    if(!originMutated && ArrayBacking!=null && ArrayBacking.SnapshotLoaded &&
                       ArrayBacking.AdditionalWindow!=null && ArrayBacking.AdditionalWindow.SnapshotLoaded &&
                       machine.SystemBus.TryGetCurrentCPU(out var originCpu))
                    {
                        OriginGuestWords++;
                        OriginGuestBytes+=lanes;
                        for(uint j=0;j<lanes;j++)if(((value>>(int)(8*j))&255u)!=255u)OriginNonErasedBytes++;
                    }
                }
                FifoReads++;"""),
(b"            pendingArray=arrayData;pendingArrayAddress=address;pendingArrayOffset=0;",
 b"            pendingArray=arrayData;pendingArrayAddress=address;pendingArrayOffset=0;\n            originRemaining=readArray ? count : 0;"),
(b'            EraseBusy=false;WriteEnabled=false;SectorEraseCompletions++;',
 b'            originMutated=true;\n            EraseBusy=false;WriteEnabled=false;SectorEraseCompletions++;'),
(b'            ProgramBusy=false;WriteEnabled=false;PageProgramCompletions++;ProgramBytesCommitted+=(uint)activeProgram.Length;activeProgram=null;',
 b'            originMutated=true;\n            ProgramBusy=false;WriteEnabled=false;PageProgramCompletions++;ProgramBytesCommitted+=(uint)activeProgram.Length;activeProgram=null;'),
(b'            erase.Reset();EraseBusy=false;SectorEraseStarts=SectorEraseCompletions=LastEraseAddress=pendingSector=0;',
 b'            originRemaining=0; // Keep lifetime origin evidence across controller reset.\n            erase.Reset();EraseBusy=false;SectorEraseStarts=SectorEraseCompletions=LastEraseAddress=pendingSector=0;'),
)
def derive(raw):
    # Only observe in the exact frozen controller; candidate backing import
    # must already be present. Verify reversibility of every replacement.
    lab.require(b"public void LoadCommittedImage(byte[] image)" in raw,"snapshot API required")
    changed=raw
    for old,new in PATCHES:
        lab.require(changed.count(old)==1 and changed.count(new)==0,"origin trace anchor")
        changed=changed.replace(old,new,1)
    undo=changed
    for old,new in reversed(PATCHES):
        lab.require(undo.count(new)==1,"origin trace reversal")
        undo=undo.replace(new,old,1)
    lab.require(undo==raw,"unrelated controller change")
    return changed

def assess(record,loaded):
    lab.require(set(record)=={"words","bytes","non_erased"} and all(type(v) is int and v>=0 for v in record.values()),"origin counts")
    w,b,n=(record[k] for k in ("words","bytes","non_erased"))
    lab.require(w<=b<=4*w and n<=b and (loaded or w==b==n==0),"origin bounds")
    return dict(restored_fifo_words=w,restored_fifo_bytes=b,restored_non_erased_bytes=n,
                restored_non_erased_guest_read_verified=loaded and n>0,
                application_data_consumption_verified=False)
