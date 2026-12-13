"""Read AVI container metadata from ZIP streams without extracting a video."""
import io
import struct
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

out=Path(__file__).resolve().parents[1]
data_dir=out.parent/"Data"

def chunks(data):
    while len(data)>=8:
        kind,length=struct.unpack_from("<4sI",data)
        if len(data)<8+length:
            break
        yield kind,data[8:8+length]
        data=data[8+length+(length%2):]

def parse(handle: io.BufferedIOBase):
    riff,_,kind=struct.unpack("<4sI4s",handle.read(12))
    if (riff,kind)!=(b"RIFF",b"AVI "):
        raise ValueError("Expected RIFF AVI")
    while True:
        header=handle.read(8)
        if len(header)<8:
            raise ValueError("Missing hdrl metadata")
        tag,length=struct.unpack("<4sI",header)
        if tag==b"LIST":
            subtype=handle.read(4)
            if subtype==b"hdrl":
                blocks=list(chunks(handle.read(length-4)))
                break
            handle.seek(length-4+length%2,1)
        else:
            handle.seek(length+length%2,1)
    main=next(payload for key,payload in blocks if key==b"avih")
    microseconds,_,_,_,frame_count,_,_,_,width,height=struct.unpack_from("<10I",main)
    for key,payload in blocks:
        if key!=b"LIST" or payload[:4]!=b"strl":
            continue
        stream=next((body for name,body in chunks(payload[4:]) if name==b"strh"),b"")
        if stream[:4]==b"vids":
            scale,rate=struct.unpack_from("<II",stream,20)
            fps=rate/scale
            return dict(width=width,height=height,avi_frames=frame_count,
                        fps=fps,avih_usec_per_frame=microseconds,
                        nominal_duration_s=frame_count/fps,
                        codec=stream[4:8].decode("ascii",errors="replace"))
    raise ValueError("Missing AVI video stream header")

def main():
    inv=pd.read_csv(out/"results/archive_inventory.csv")
    rows=[]
    for archive,members in inv[inv.member.str.endswith("/vid.avi")].groupby("archive"):
        with ZipFile(data_dir/archive) as z:
            for entry in members.itertuples():
                row=dict(subject=entry.subject,archive=archive,video_path=entry.member,size_bytes=entry.size_bytes)
                try:
                    with z.open(entry.member) as handle:
                        row.update(parse(handle),status="header parsed")
                except (struct.error,ValueError,StopIteration,ZeroDivisionError) as error:
                    row.update(status="header failed",reason=str(error))
                rows.append(row)
    report=pd.DataFrame(rows)
    report.sort_values("subject",key=lambda col:col.str[7:].astype(int)).to_csv(out/"results/video_header_inventory.csv",index=False)
    print(report.status.value_counts().to_string())
    print(report[["fps","nominal_duration_s"]].describe().to_string())

if __name__=="__main__":
    main()
