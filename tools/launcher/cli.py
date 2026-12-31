# SPDX-License-Identifier: BSD-2-Clause-Patent
import argparse, json
from pathlib import Path
from core import STEPS, inspect, report, image_check

def main():
    p=argparse.ArgumentParser(description='Baldur Launcher read-only preflight')
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--mode',choices=STEPS,default='install');p.add_argument('--usb',action='store_true',help='explicitly query sole USB ADB device');p.add_argument('--image',type=Path);p.add_argument('--sha256',default='');a=p.parse_args()
    checks=inspect(a.repo,a.usb); image=image_check(a.image,a.sha256) if a.image else None
    print(json.dumps(report(a.mode,checks,image),indent=2,ensure_ascii=False))
if __name__=='__main__':main()
