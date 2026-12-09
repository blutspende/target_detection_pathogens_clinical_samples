#!/usr/bin/env python3
import argparse
from guard_v4 import check_write
p=argparse.ArgumentParser();sub=p.add_subparsers(dest='command',required=True)
r=sub.add_parser('reduce');r.add_argument('input');r.add_argument('output')
s=sub.add_parser('select')
for n in ('kraken_output','kraken_report','fasta','query','ids_csv','rank'):s.add_argument(n)
s.add_argument('--taxonomy');s.add_argument('--policy',choices=['all','selected','disabled'],default='selected')
a=p.parse_args()
if a.command=='reduce':
 from evidence import read_ledger,write_ledger
 check_write(a.output);write_ledger(a.output,read_ledger(a.input))
else:
 from kraken_selection import select_query
 check_write(a.query);check_write(a.ids_csv)
 select_query(a.fasta,a.kraken_output,a.kraken_report,a.query,a.ids_csv,a.policy,int(a.rank) if a.rank.isdigit() else a.rank,a.taxonomy)
