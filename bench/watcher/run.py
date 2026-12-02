"""Заміри сторожа на різних мовах.

Збірка (з bench/watcher/):
  mkdir -p build && swiftc -O watch.swift -o build/watch-swift
  dotnet publish watch.csproj -c Release -r osx-arm64 -p:PublishAot=true -p:InvariantGlobalization=true -o build/aot
  dotnet publish watch.csproj -c Release -o build/jit
Запуск:  python3 run.py [секунд]
"""
import subprocess, time, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
cmds = {
 "Swift":        [f"{HERE}/build/watch-swift"],
 ".NET AOT":     [f"{HERE}/build/aot/watch"],
 ".NET (JIT)":   ["dotnet", f"{HERE}/build/jit/watch.dll"],
 "Python":       ["python3", "-I", f"{HERE}/watch.py"],
 "Node.js":      ["node", f"{HERE}/watch.mjs"],
}
DUR = int(sys.argv[1]) if len(sys.argv) > 1 else 60
def cpu_s(pid):
    t = subprocess.run(["ps","-o","time=","-p",str(pid)],capture_output=True,text=True).stdout.strip()
    m, s = t.split(":"); return int(m)*60+float(s)
def rss(pid):
    return int(subprocess.run(["ps","-o","rss=","-p",str(pid)],capture_output=True,text=True).stdout.strip())/1024
for name, c in cmds.items():
    starts=[]
    for _ in range(5):
        t0=time.perf_counter(); p=subprocess.Popen(c,stdout=subprocess.PIPE,text=True); p.stdout.readline(); starts.append((time.perf_counter()-t0)*1000); p.kill(); p.wait()
    p=subprocess.Popen(c,stdout=subprocess.PIPE,text=True); first=p.stdout.readline().strip()
    time.sleep(3); c0=cpu_s(p.pid); time.sleep(DUR); c1=cpu_s(p.pid); r=rss(p.pid)
    p.kill(); p.wait()
    print(f"{name:12} старт {sorted(starts)[2]:6.0f} мс | памʼять {r:6.1f} МБ | CPU за {DUR}с {c1-c0:5.2f} с ({(c1-c0)/DUR*100:.3f}%) | {first}", flush=True)
