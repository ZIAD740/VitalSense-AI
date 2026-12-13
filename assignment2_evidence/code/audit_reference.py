import sys
from pathlib import Path
from zipfile import ZipFile
import numpy as np
import pandas as pd
root=Path.cwd()
sys.path.insert(0,str(root/"scripts"))

output=root/"assignment2_evidence/results"
archive=pd.read_csv(output/"archive_inventory.csv")
rows=[]
for _, entry in archive[archive.member.str.endswith("ground_truth.txt")].iterrows():
    with ZipFile(root/"Data"/entry.archive) as z, z.open(entry.member) as handle:
        a=np.loadtxt(handle)
    times=a[2]
    rows.append(dict(subject=entry.subject,rows=a.shape[0],samples=a.shape[1],nonfinite=int((~np.isfinite(a)).sum()),
                     repeated_timestamps=int((np.diff(times)==0).sum()),backward_timestamps=int((np.diff(times)<0).sum()),
                     span_s=times[-1]-times[0],endpoint_rate_hz=(len(times)-1)/(times[-1]-times[0])))
pd.DataFrame(rows).to_csv(output/"ground_truth_quality.csv",index=False)


from estimate_heart_rate import main,plt
plt.show=lambda:None
from contextlib import redirect_stdout
import io

source_check=io.StringIO()
with redirect_stdout(source_check):
    main()
report=source_check.getvalue()
(root/"assignment2_evidence/logs/subject36_original_baseline.log").write_text(report,encoding="utf-8")
print(report)


