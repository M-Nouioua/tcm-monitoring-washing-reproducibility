"""
Window-level leakage staircase on the NASA/UC-Berkeley milling dataset.
Same classifier and features throughout; only the DATA SPLIT changes:
  (A) window-random k-fold  -> leakage-prone (windows of one cut straddle the split)
  (B) cut-disjoint (GroupKFold by cut) -> whole cuts held out
  (C) leave-one-condition-out -> genuine cross-condition generalisation
This is the direct TCM analogue of the paper's Fig. 23 staircase, with REAL numbers.
"""
import scipy.io as sio, numpy as np, json
from pathlib import Path
import warnings
from scipy.stats import kurtosis, skew
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, GroupKFold, LeaveOneGroupOut, cross_val_predict
from sklearn.metrics import accuracy_score

np.random.seed(0)
HERE = Path(__file__).resolve().parent
MAT = HERE / "mill.mat"
m = sio.loadmat(MAT, struct_as_record=False, squeeze_me=False)['mill'][0]
CH = ["smcAC","smcDC","vib_table","vib_spindle","AE_table","AE_spindle"]
W = 10          # windows per cut
THR = 0.45      # worn if VB >= 0.45 mm (standard wear-limit region)

def wfeat(x):
    x = np.asarray(x, dtype=float).ravel(); x = x[np.isfinite(x)]
    if x.size < 8: return [0]*8
    rms = np.sqrt(np.mean(x**2))
    # SciPy correctly returns NaN for undefined standardised moments of
    # numerically constant segments; the classifier used here supports missing
    # values. Suppress only the expected precision-loss diagnostic.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Precision loss occurred", category=RuntimeWarning)
        ku, sk = float(kurtosis(x)), float(skew(x))
    return [x.mean(), x.std(), rms, ku, sk,
            np.max(np.abs(x)), np.ptp(x), np.mean(np.abs(x))]

Xr, y, cut_id, case = [], [], [], []
cid = 0
for c in m:
    vb = np.asarray(c.VB, dtype=float).ravel()
    if vb.size == 0 or not np.isfinite(vb[0]): continue
    lab = int(vb[0] >= THR)
    ca = int(np.asarray(c.case).ravel()[0])
    sigs = [np.asarray(getattr(c, ch), dtype=float).ravel() for ch in CH]
    n = min(len(s) for s in sigs); step = n // W
    if step < 8: continue
    for w in range(W):
        seg = slice(w*step, (w+1)*step)
        fv = []
        for s in sigs: fv += wfeat(s[seg])
        Xr.append(fv); y.append(lab); cut_id.append(cid); case.append(ca)
    cid += 1

X = np.array(Xr); y = np.array(y); cut_id = np.array(cut_id); case = np.array(case)
print(f"cuts: {cid} | windows: {len(y)} | features: {X.shape[1]} | conditions: {len(set(case))}")
print(f"class balance: worn={y.sum()} sharp={(1-y).sum()} | majority baseline={100*max(y.mean(),1-y.mean()):.1f}%")

def rf(): return RandomForestClassifier(n_estimators=300, random_state=0, n_jobs=-1)

# (A) window-random k-fold (leakage-prone)
accsA=[]
for seed in range(5):
    yp = cross_val_predict(rf(), X, y, cv=StratifiedKFold(5, shuffle=True, random_state=seed))
    accsA.append(accuracy_score(y, yp))
A, Asd = 100*np.mean(accsA), 100*np.std(accsA)

# (B) cut-disjoint (GroupKFold by cut)
ypB = cross_val_predict(rf(), X, y, cv=GroupKFold(5), groups=cut_id)
B = 100*accuracy_score(y, ypB)
perB=[]
for tr,te in GroupKFold(5).split(X,y,cut_id):
    perB.append(accuracy_score(y[te], rf().fit(X[tr],y[tr]).predict(X[te])))
Bsd=100*np.std(perB)

# (C) leave-one-condition-out
logo=LeaveOneGroupOut()
ypC = cross_val_predict(rf(), X, y, cv=logo, groups=case)
C = 100*accuracy_score(y, ypC)
perC=[]
for tr,te in logo.split(X,y,case):
    perC.append(accuracy_score(y[te], rf().fit(X[tr],y[tr]).predict(X[te])))
Csd=100*np.std(perC)

print("\n============ REAL MEASURED STAIRCASE (NASA milling) ============")
print(f"(A) window-random k-fold  (leakage-prone)     : {A:5.1f}% +/- {Asd:.1f}")
print(f"(B) cut-disjoint          (group-disjoint)    : {B:5.1f}% +/- {Bsd:.1f}")
print(f"(C) leave-one-condition-out (cross-condition) : {C:5.1f}% +/- {Csd:.1f}")
print(f"    A-to-C difference = {A-C:.1f} points; A-to-B difference = {A-B:.1f} points")

out={"dataset":"NASA/UC-Berkeley milling","cuts":int(cid),"windows":int(len(y)),
     "features":int(X.shape[1]),"conditions":int(len(set(case))),"windows_per_cut":W,
     "threshold_mm":THR,"majority_baseline":round(100*max(y.mean(),1-y.mean()),1),
     "A_window_random":round(A,1),"A_sd":round(Asd,1),
     "B_cut_disjoint":round(B,1),"B_sd":round(Bsd,1),
     "C_leave_one_condition_out":round(C,1),"C_sd":round(Csd,1),
     "drop_A_to_C":round(A-C,1),"leakage_inflation_A_to_B":round(A-B,1)}
(HERE / "result.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(f"\nsaved {HERE / 'result.json'}")
