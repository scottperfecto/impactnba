cd /tmp/claude-0/s/677346600498/scratchpad/rebuild3/h
python3 po_test.py 2000-01 2001-02 2002-03 2003-04 2005-06 2006-07 2010-11 2011-12 2012-13 2013-14 2014-15 2015-16 2016-17 2017-18 2018-19 2020-21 2021-22 2022-23 2023-24 2024-25 2025-26 > po_cache.log 2>&1
python3 po_dev.py > po_dev.log 2>&1
echo PODEVDONE >> po_dev.log
