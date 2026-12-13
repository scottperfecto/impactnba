set -x
cd /tmp/claude-0/s/677346600498/scratchpad/rebuild3/h
while ! grep -q LIVEDONE ../live.log 2>/dev/null; do sleep 30; done
python3 data.py 2000-01 2001-02 2002-03 2003-04 2004-05 2005-06 2006-07 2007-08 2008-09 2009-10 2010-11 2011-12 2012-13 2013-14 2014-15 2015-16 2016-17 2017-18 2018-19 2020-21 2021-22 2022-23 2023-24 2024-25 2025-26 > data.log 2>&1
python3 step2_cache.py raw,A,B,AB,ABC > s2_cache.log 2>&1
python3 step2_cache.py raw,AB weekly > s2_cache_w.log 2>&1
python3 step2_actual.py > step2_actual.log 2>&1
python3 step2_base.py > step2_base.log 2>&1
python3 step2_projected.py > step2_projected.log 2>&1
python3 step2_weekly.py > step2_weekly.log 2>&1
python3 step3.py > step3.log 2>&1
python3 run.py base AR B4 C D E F G1 > run.log 2>&1
python3 report.py AR B4 C D E F G1 > report.log 2>&1
echo PIPEDONE
