
local_flags="--nosleep --noclean --nosync"

##### Imaging
# db.SQL("select assoc_name, max(instrument_name) as instrument_name, count(*), max(t_min), max(status) as status from assoc_table where filter = 'F814W' and status = 2 group by assoc_name order by max(t_min) desc limit 15")

# ACS/WFC
python app.py --assoc --assoc_name=j041620m2407_0001_fjz_any_acswfc_f814w ${local_flags}

# WFC3/UVIS
python app.py --assoc --assoc_name=j041736m1154_0458_f7c_macs-j0417-sn_wfc3uvis_f814w ${local_flags}

# WFC3/IR
python app.py --assoc --assoc_name=j072316m7327_ft8_smacs0723-glsn-1_wfc3ir_f160w_0005 ${local_flags}

# NIRCam SW
python app.py --assoc --assoc_name=j001356m3019_lapis-214p09645001-10790-f150w_00085 ${local_flags}

# NIRCam LW
python app.py --assoc --assoc_name=j001356m3019_lapis-216p09645001-10790-f356w_00004 ${local_flags}

# NIRCam WFSS
python app.py --assoc --assoc_name=j100008p0209_c3d-11-5893-f356w-f444w-grismr_00130 ${local_flags}

# MIRI Imaging
python app.py --assoc --assoc_name=j001408m3022_abell2744-11373-f770w_00006 ${local_flags}


##### Spectroscopy

# MSA
python app.py --msa --file=jw04233005001_03101_00002_nrs1_rate.fits ${local_flags}
python app.py --msa --file=jw04233005001_03101_00003_nrs1_rate.fits ${local_flags}
python app.py --msa --file=jw04233005001_03101_00004_nrs1_rate.fits ${local_flags}

# Combine
rm -rf rubies-egs51-v4_4233_19489*

python app.py --msa-combine --key=4233_19489 ${local_flags}

rm -rf rubies-egs51-v4_4233_19489-remote
cp -R rubies-egs51-v4_4233_19489 rubies-egs51-v4_4233_19489-remote

rm -rf rubies-egs51-v4_4233_19489/*

# Combine from local files
cp rubies-egs51-v4*nrs1/*4233_19489* rubies-egs51-v4*nrs1/*gbkg* rubies-egs51-v4_4233_19489/

python app.py --msa-combine --key=4233_19489 --noskip ${local_flags}

#### FS
python app.py --fs --obsid=06716004001 ${local_flags}

#### IFU
python app.py --ifu --rowid=14390 ${local_flags}  # G140H NRS2
# jw12510001001_02103_00001       DD   G235M     NRS1  875.333     1      12 25114        4
# jw12510001001_02103_00001       DD   G235M     NRS2  875.333     1      12 25113        4
python app.py --ifu --rowid=25114 ${local_flags}  # G235M NRS1
python app.py --ifu --rowid=25113 ${local_flags}  # G235M NRS2

