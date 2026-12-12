using System.Buffers.Binary;

namespace Pastebound;

// GDI+ does not expose PNG eXIf on all supported Windows versions.
// Read only the primary, inline orientation field. The original stays byte-for-byte intact.
internal static class PngOrientation
{
    public static int Read(Stream file)
    {
        file.Position=8;
        Span<byte> header=stackalloc byte[8];
        // Bound work for optional metadata. Ignore unusual or invalid profiles.
        for(int i=0;i<1024 && file.Length-file.Position>=12;i++){
            file.ReadExactly(header);
            var length=BinaryPrimitives.ReadUInt32BigEndian(header);
            if(header[4..].SequenceEqual("eXIf"u8)){
                // Treat a rejected profile as upright. Never ask the platform to
                // interpret the same invalid bytes a second time.
                if(length is < 26 or > 65536 || length>file.Length-file.Position-4)return 1;
                var chunk=new byte[length+4];
                header[4..].CopyTo(chunk);
                file.ReadExactly(chunk.AsSpan(4));
                file.ReadExactly(header[..4]);
                if(Crc(chunk)!=BinaryPrimitives.ReadUInt32BigEndian(header))return 1;
                return Math.Max(1,ReadDirectory(chunk.AsSpan(4)));
            }
            if(length>file.Length-file.Position-4 || header[4..].SequenceEqual("IEND"u8))break;
            file.Position+=length+4;
        }
        return 0;
    }

    private static int ReadDirectory(ReadOnlySpan<byte> data)
    {
        bool little=data[..4].SequenceEqual("II*\0"u8);
        if(!little && !data[..4].SequenceEqual("MM\0*"u8))return 0;
        ushort Short(ReadOnlySpan<byte> v)=>little?BinaryPrimitives.ReadUInt16LittleEndian(v):BinaryPrimitives.ReadUInt16BigEndian(v);
        uint Long(ReadOnlySpan<byte> v)=>little?BinaryPrimitives.ReadUInt32LittleEndian(v):BinaryPrimitives.ReadUInt32BigEndian(v);
        var offset=Long(data[4..]);
        if(offset<8 || offset>data.Length-6)return 0;
        var directory=data[(int)offset..];
        int count=Short(directory);
        if(count>(directory.Length-6)/12)return 0;
        for(int i=0;i<count;i++){
            var entry=directory.Slice(2+i*12,12);
            if(Short(entry)==0x112 && Short(entry[2..])==3 && Long(entry[4..])==1){
                int value=Short(entry[8..]);
                return value is >=1 and <=8?value:0;
            }
        }
        return 0;
    }

    private static uint Crc(ReadOnlySpan<byte> bytes)
    {
        uint crc=uint.MaxValue;
        foreach(var b in bytes){
            crc^=b;
            for(int i=0;i<8;i++)crc=(crc>>1)^((crc&1)==1?0xedb88320u:0u);
        }
        return ~crc;
    }
}
