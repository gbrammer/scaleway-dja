import os
import json
import logging
import time
import traceback
import sys
import importlib
import socket
import secrets

try:
    import boto3

    from grizli.aws import db
    from grizli import utils

    from msaexp.cloud import ifu, msa

except ImportError:
    # ignore for now
    ifu = msa = None
    pass

try:
    from grizli.aws import visit_processor
except ImportError:
    visit_processor = None

import fixed_slit

import logging_loki
from flask import Flask, request

if os.path.exists("/GrizliImaging"):
    WORKING_DIRECTORY = "/GrizliImaging"
else:
    WORKING_DIRECTORY = os.getcwd()


def get_hashroot():
    hash_key = secrets.token_urlsafe(16)[:6]
    return hash_key.lower().replace("-", "x")


THIS_HOST = socket.gethostname()
if "deployment" in THIS_HOST:
    THIS_HOST = "deployment-" + THIS_HOST.split("-")[-1]

THIS_HASH = get_hashroot()

HASH_HOST = f"[{THIS_HASH} {THIS_HOST}]".replace(
    "Gabriels-MacBook-Pro.local", "macbook-pro.local"
)

DEFAULT_PORT = "8080"

import matplotlib.pyplot as plt

style_file = "default.mplstyle"
for path_ in [".", "/root/scaleway-dja/processor-instance/app"]:
    if os.path.exists(os.path.join(path_, style_file)):
        plt.style.use(os.path.join(path_, style_file))
        break

app = Flask(__name__)

try:
    handler_kwargs = dict(
        url=f"{os.getenv('COCKPIT_LOG_URL')}/loki/api/v1/push",
        tags={"job": "logs_from_python"},
        auth=(os.getenv("COCKPIT_API_KEY"), os.getenv("COCKPIT_LOG_TOKEN")),
        # auth=(os.getenv("COCKPIT_LOG_TOKEN")),
        version="1",
    )

    has_key = {}

    keyfail = False
    for key in [
        "COCKPIT_LOG_URL",
        "COCKPIT_LOG_TOKEN",
        # 'COCKPIT_API_KEY',
    ]:
        if os.getenv(key) is None:
            has_key[key] = False
            print(f"env: {key} not set")
            keyfail = True
        else:
            has_key[key] = True

    if keyfail:
        raise ValueError

    log_formatter = logging.Formatter(
        HASH_HOST + " - %(name)s - %(levelname)s -  %(message)s"
    )

    handler = logging_loki.LokiHandler(**handler_kwargs)
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(log_formatter)
    # logger.addHandler(handler)

    # ch = logging.StreamHandler()
    # ch.setLevel(logging.DEBUG)
    # ch.setFormatter(log_formatter)
    #
    # logger.addHandler(ch)
    #
    # logger.info(f"initialize logger")

    has_loki_logger = True

except:

    has_loki_logger = False

app.logger.setLevel(logging.DEBUG)
app.logger.debug(f"has_loki_logger: {has_loki_logger}")
app.logger.debug(f"log hash: {HASH_HOST}")

if has_loki_logger:
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.DEBUG)

    if ifu is not None:
        ifu.LOGGER.addHandler(handler)
        ifu.LOGGER.setLevel(logging.DEBUG)

    if msa is not None:
        msa.LOGGER.addHandler(handler)
        msa.LOGGER.setLevel(logging.DEBUG)

modules = ["grizli", "msaexp", "jwst", "numpy"]
module_versions = {}
for mod in modules:
    try:
        module_versions[mod] = importlib.import_module(mod).__version__
    except ImportError:
        module_versions[mod] = None

app.logger.info(f"modules: {json.dumps(module_versions)}")

# logger.root.level = logging.DEBUG


@app.route("/", methods=["GET", "POST"])
def app_root():

    app.logger.info(f"request args: {json.dumps(request.args)}")

    os.chdir(WORKING_DIRECTORY)

    if request.method == "POST":
        json_data = json.loads(request.data.replace(b",\n}", b"}"))

        if 0:
            raise ValueError(f"xxx raw request.data: {request.data}")

        POST = f"POST: {json_data}"

        app.logger.info(f"post data: {json.dumps(json_data)}")

        if "runmode" in json_data:
            runmode = json_data.pop("runmode")

            initialize_with_sleep()

            if runmode == "initialize":
                initialize_with_sleep(**json_data)
            elif runmode == "ifu":
                run_one_ifu(**json_data)
            elif runmode == "ifu-product":
                run_one_ifu_product(**json_data)
            elif runmode == "msa":
                run_one_msa(**json_data)
            elif runmode == "assoc":
                run_one_assoc(**json_data)
            elif runmode == "another":
                another_function(**json_data)
            else:
                app.logger.error(f"runmode={runmode} not recognized")

    else:
        POST = "GET"

    doc = f"""<!DOCTYPE html>
<html>
<body>
<h1>Hello from Flask on Scaleway Serverless!</h1>

has_loki_logger: {has_loki_logger}

module_versions:

{json.dumps(module_versions)}

has_keys: {json.dumps(has_key)}

request args: {json.dumps(request.args)}

{POST}

</body>
</html>"""
    return doc


def initialize_with_sleep(tmax=10, **json_data):
    """ """
    import time
    import numpy as np

    sleep_time = np.random.rand() * tmax
    app.logger.info(
        f"initialize: {json.dumps(json_data)} + sleep for {sleep_time:.2f} s"
    )

    time.sleep(sleep_time)


def another_function(**json_data):
    """
    Test for logging
    """
    app.logger.info(f"another_function: {json.dumps(json_data)}")


def run_all_tiles(argv=sys.argv):

    import drizzled_tiles
    drizzled_tiles.wrapper(argv, suffix=f"_{THIS_HASH}")


def run_one_fs(**json_data):
    """
    Run a FS object
    """
    import jwst
    from packaging.version import Version

    context = None
    if Version(jwst.__version__) >= Version("3.0"):
        context = "jwst_1584.pmap"   # 2026-11-23, jwst==3.0.0

    for arg in sys.argv:
        if arg.startswith("--context"):
            context = arg.split("=")[1]

    if context is not None:
        print(f"Use CRDS_CONTEXT='{context}'")

        os.environ["CRDS_CONTEXT"] = context
    
    rowid = json_data["row"]["rowid"]
    lockfile = os.path.join(WORKING_DIRECTORY, f"fs_{rowid}.lock")

    if os.path.exists(lockfile) & ("force" not in json_data):
        app.logger.critical(f"run_one_fixed_slit: {lockfile} found")
        return False

    with open(lockfile, "w") as fp:
        fp.write(time.ctime() + "\n")

    fixed_slit.run_one_fixed_slit(**json_data)
    os.remove(lockfile)


def run_one_ifu(**json_data):
    """
    Run a file with status = 0
    """

    if "sync" not in json_data:
        json_data["sync"] = True

    if "clean" not in json_data:
        json_data["clean"] = 3

    # instance_hash = get_hashroot()
    app.logger.info(f"run_one_preprocess_ifu: {json.dumps(json_data)}")

    if "rowid" not in json_data:
        app.logger.error(f"run_one_preprocess_ifu: 'rowid' not specified")
        return False

    lockfile = os.path.join(WORKING_DIRECTORY, "ifu_{rowid}.lock".format(**json_data))

    if os.path.exists(lockfile) & ("force" not in json_data):
        app.logger.critical(f"run_one_preprocess_ifu: {lockfile} found")
        return False

    with open(lockfile, "w") as fp:
        fp.write(time.ctime() + "\n")

    try:
        row = ifu.run_one_preprocess_ifu(**json_data)
    except Exception as exc:
        exc_info = sys.exc_info()
        exc_report = "".join(traceback.format_exception(*exc_info))
        app.logger.error(f"run_one_preprocess_ifu: {exc_report}")

    app.logger.info(f"run_one_preprocess_ifu: complete")
    os.remove(lockfile)


def run_one_ifu_product(**json_data):
    """
    Run a file with status = 0
    """

    if "sync" not in json_data:
        json_data["sync"] = True

    if "clean" not in json_data:
        json_data["clean"] = 3

    # instance_hash = get_hashroot()
    app.logger.info(f"run_one_ifu_product: {json.dumps(json_data)}")

    if "rowid" not in json_data:
        app.logger.error(f"run_one_ifu_product: 'rowid' not specified")
        return False

    lockfile = os.path.join(
        WORKING_DIRECTORY, "ifu_product_{rowid}.lock".format(**json_data)
    )

    if os.path.exists(lockfile) & ("force" not in json_data):
        app.logger.critical(f"run_one_preprocess_ifu: {lockfile} found")
        return False

    with open(lockfile, "w") as fp:
        fp.write(time.ctime() + "\n")

    try:
        row = ifu.run_one_products_ifu(**json_data)
    except Exception as exc:
        exc_info = sys.exc_info()
        exc_report = "".join(traceback.format_exception(*exc_info))
        app.logger.error(f"run_one_ifu_product: {exc_report}")

    app.logger.info(f"run_one_ifu_product: complete")
    os.remove(lockfile)


# @app.route('/msa', methods=["GET", "POST"])
def run_one_msa(**json_data):
    """
    Run a file with status = 0
    """

    if "sync" not in json_data:
        json_data["sync"] = True

    app.logger.info(f"run_one_msa_preprocess: {json.dumps(json_data)}")

    if "file" not in json_data:
        app.logger.error(f"run_one_msa_preprocess: 'file' not specified")
        return False

    lockfile = os.path.join(
        WORKING_DIRECTORY, "msa_" + json_data["file"].replace("rate.fits", "rate.lock")
    )

    if os.path.exists(lockfile) & ("force" not in json_data):
        app.logger.critical(f"run_one_msa_preprocess: {lockfile} found")
        return False

    with open(lockfile, "w") as fp:
        fp.write(time.ctime() + "\n")

    try:
        row = msa.run_one_msa_preprocess(**json_data)
    except Exception as exc:
        exc_info = sys.exc_info()
        exc_report = "".join(traceback.format_exception(*exc_info))
        app.logger.error(f"run_one_msa_preprocess: {exc_report}")

    app.logger.info(f"run_one_msa_preprocess: complete")
    os.remove(lockfile)


def run_one_assoc(**json_data):
    """
    Run a file with status = 0
    """
    import jwst
    from packaging.version import Version

    # Match AWS EC2
    # if os.getenv('CRDS_CONTEXT') is None:
    #     context = "jwst_1293.pmap"
    # else:
    #     context = os.getenv('CRDS_CONTEXT')

    context = "jwst_1293.pmap"
    if Version(jwst.__version__) >= Version("3.0"):
        context = "jwst_1584.pmap"   # 2026-11-23, jwst==3.0.0

    #os.environ["CRDS_CONTEXT"] = "jwst_1293.pmap"

    # Catch flats updated 2025-02-18
    # os.environ['CRDS_CONTEXT'] = "jwst_1401.pmap"

    for arg in sys.argv:
        if arg.startswith("--context"):
            context = arg.split("=")[1]

    print(f"Use CRDS_CONTEXT='{context}'")

    os.environ["CRDS_CONTEXT"] = context

    if "sync" not in json_data:
        json_data["sync"] = True

    if "clean" not in json_data:
        json_data["clean"] = 3

    # instance_hash = get_hashroot()
    app.logger.info(f"run_one_assoc: {json.dumps(json_data)}")

    if visit_processor is None:
        app.logger.critical(
            f"run_one_assoc: failed to import grizli.aws.visit_processor"
        )
        return False

    if "assoc_name" not in json_data:
        app.logger.critical(f"run_one_assoc: 'assoc_name' not specified")
        return False

    assoc = json_data.pop("assoc_name")

    lockfile = os.path.join(WORKING_DIRECTORY, f"assoc_{assoc}.lock")

    if os.path.exists(lockfile) & ("force" not in json_data):
        app.logger.critical(f"run_one_assoc: {lockfile} found")
        return False

    with open(lockfile, "w") as fp:
        fp.write(time.ctime() + "\n")

    try:
        visit_processor.process_visit(assoc, **json_data)
        # pass

    except Exception as exc:
        exc_info = sys.exc_info()
        exc_report = "".join(traceback.format_exception(*exc_info))
        app.logger.error(f"run_one_assoc: {exc_report}")

    app.logger.info(f"run_one_assoc: {json.dumps(json_data)}")
    app.logger.info(f"run_one_assoc: complete")
    os.remove(lockfile)


if __name__ == "__main__":
    # app.run(host='0.0.0.0', port=8080)

    json_data = {"message": "local_test"}

    DO_SLEEP = "--nosleep" not in sys.argv

    DO_SLEEP &= "--tiles" not in sys.argv

    if DO_SLEEP:
        _ = initialize_with_sleep(tmax=16)

    import jwst
    from packaging.version import Version

    context = None
    if Version(jwst.__version__) >= Version("3.0"):
        context = "jwst_1584.pmap"   # 2026-11-23, jwst==3.0.0

    for arg in sys.argv:
        if arg.startswith("--context"):
            context = arg.split("=")[1]

    if context is not None:
        print(f"Use CRDS_CONTEXT='{context}'")

        os.environ["CRDS_CONTEXT"] = context

    #####
    # IFU exposure preprocessing
    #####
    if "--ifu" in sys.argv:

        if "--fixed" in sys.argv:
            # 15601 jw05766001001_02101_00005_nrs1
            # 14390 jw06579001001_02101_00001
            json_data["rowid"] = 14390

        if "--noclean" in sys.argv:
            json_data["clean"] = False

        if "--nosync" in sys.argv:
            json_data["sync"] = False

        for arg in sys.argv:
            if arg.startswith("--rowid"):
                json_data["rowid"] = int(arg.split("=")[1])

        if "rowid" not in json_data:
            rows = db.SQL(
                "select rowid from nirspec_ifu_exposures where status = 0 ORDER BY RANDOM()"
            )

            finished_file = os.path.join(WORKING_DIRECTORY, "ifu_finished.txt")
            if len(rows) == 0:
                with open(finished_file, "a") as fp:
                    fp.write(time.ctime() + "\n")

                print("Nothing to do for nirspec_ifu_exposures")
                sys.exit()
            else:
                if os.path.exists(finished_file):
                    os.remove(finished_file)

            json_data["rowid"] = int(rows["rowid"][0])

        run_one_ifu(**json_data)

    #####
    # IFU combined product
    #####
    elif "--ifu-product" in sys.argv:
        # prism test cube-03181001001_prism-clear_twa-28
        if "--fixed" in sys.argv:
            json_data["rowid"] = 594

        if "rowid" not in json_data:
            rows = db.SQL(
                "select rowid from nirspec_ifu_products where status = 0 ORDER BY RANDOM()"
            )

            finished_file = os.path.join(WORKING_DIRECTORY, "ifu-products_finished.txt")
            if len(rows) == 0:
                with open(finished_file, "a") as fp:
                    fp.write(time.ctime() + "\n")

                print("Nothing to do for nirspec_ifu_products")
                sys.exit()
            else:
                if os.path.exists(finished_file):
                    os.remove(finished_file)

            json_data["rowid"] = int(rows["rowid"][0])

        run_one_ifu_product(**json_data)

    elif "--ifu-anim" in sys.argv:
        import cube_line_animation

        if "--all" in sys.argv:
            result = "start"
            while result is not None:
                result = cube_line_animation.run_from_args(sys.argv)
                print("xxx result", result)
        else:
            result = cube_line_animation.run_from_args(sys.argv)

    elif "--ifu-anim-all" in sys.argv:
        import cube_line_animation

        result = "start"
        while result is not None:
            result = cube_line_animation.run_from_args(sys.argv)

    elif "--msa-combine" in sys.argv:
        import container
        for arg in sys.argv:
            if arg.startswith("--key"):
                json_data["key"] = arg.split("=")[1]

        if "--noclean" in sys.argv:
            json_data["clean"] = False

        if "--nosync" in sys.argv:
            json_data["sync"] = False

        if "--noskip" in sys.argv:
            json_data["skip_existing"] = False

        result = container.run_one_combine(**json_data)

    elif "--msa-combine-all" in sys.argv:
        import container

        result = "start"
        while result is not None:
            os.chdir(WORKING_DIRECTORY)
            result = container.run_one_combine()

    elif ("--msa-redshift" in sys.argv) | ("--msa-redshift-all" in sys.argv):
        import fit_msa_redshift

        argv = sys.argv + []

        if "--msa-redshift-all" in sys.argv:
            argv.append("--all")

        # Defaults are noclean and nosync
        if "--noclean" not in argv:
            argv.append("--clean")

        if "--nosync" not in argv:
            argv.append("--sync")

        lockfile = os.path.join(WORKING_DIRECTORY, f"redshift_{THIS_HASH}.lock")

        with open(lockfile, "w") as fp:
            fp.write(time.ctime() + "\n")

        status = fit_msa_redshift.handle_from_argv(argv)

        os.remove(lockfile)

    #####
    # MSA exposure preprocessing
    #####
    elif "--msa" in sys.argv:
        if "--fixed" in sys.argv:
            json_data["file"] = "jw04866002001_03101_00002_nrs2_rate.fits"

        if "--noclean" in sys.argv:
            json_data["clean"] = False

        if "--nosync" in sys.argv:
            json_data["sync"] = False

        for arg in sys.argv:
            if arg.startswith("--file"):
                file = arg.split("=")[1]
                print(f"Run for fixed file='{file}'")
                json_data["file"] = file

        if "file" not in json_data:
            rows = db.SQL(
                "select rate_file, root from preprocess_nirspec where status = 0 ORDER BY RANDOM()"
            )

            finished_file = os.path.join(WORKING_DIRECTORY, "msa_finished.txt")
            if len(rows) == 0:
                with open(finished_file, "a") as fp:
                    fp.write(time.ctime() + "\n")

                print("Nothing to do for preprocess_nirspec msa")
                sys.exit()
            else:
                if os.path.exists(finished_file):
                    os.remove(finished_file)

            json_data["file"] = rows["rate_file"][0]

        run_one_msa(**json_data)

    #####
    # NIRSpec fixed slit
    #####
    elif "--fs" in sys.argv:
        if "--fixed" in sys.argv:
            json_data["clean"] = False

            json_data["row"] = {
                "obsid": "06133005001",
                "version": "v4",
                "observed_time": 1747998172.303,
                "release_time": 1779560508.0,
                "ctime": 1753438612.140117,
                "status": 70,
                "query_yaml": "filter: null\ngrating: null\ntrim_prism_nrs2: true\n",
                "extract_yaml": "",
                "rowid": 386,
            }

        for arg in sys.argv:
            if arg.startswith("--obsid"):
                obsid = arg.split("=")[1]
                print(f"Run for fixed obsid='{obsid}'")

                rows = db.SQL(
                    f"select * from nirspec_fs_helper where obsid='{obsid}'"
                )
                json_data["row"] = dict(rows[0])
                break

        if "row" not in json_data:
            rows = db.SQL(
                "select * from nirspec_fs_helper where status = 0 ORDER BY RANDOM() LIMIT 1"
            )

            finished_file = os.path.join(WORKING_DIRECTORY, "fs_finished.txt")
            if len(rows) == 0:
                with open(finished_file, "a") as fp:
                    fp.write(time.ctime() + "\n")

                print("Nothing to do for preprocess_nirspec fs")
                sys.exit()
            else:
                if os.path.exists(finished_file):
                    os.remove(finished_file)

            json_data["row"] = dict(rows[0])

        if "--noclean" in sys.argv:
            json_data["clean"] = False

        if "--nosync" in sys.argv:
            json_data["sync"] = False

        if "--abort" in sys.argv:
            json_data["abort"] = True

        run_one_fs(**json_data)

    #####
    # Cutout tiles
    #####
    elif "--tiles" in sys.argv:
        if os.path.exists("/GrizliImaging/"):
            TILES_PATH = "/GrizliImaging/Tiles"
        else:
            TILES_PATH = "/tmp/Tiles"

        tiles_finished = os.path.join(TILES_PATH, "finished.txt")
        if os.path.exists(tiles_finished):
            print(f"Nothing to do for tiles - {tiles_finished}")
            sys.exit()


        lockfile = os.path.join(WORKING_DIRECTORY, f"tiles_{THIS_HASH}.lock")

        with open(lockfile, "w") as fp:
            fp.write(time.ctime() + "\n")

        run_all_tiles(argv=sys.argv)

        os.remove(lockfile)

    #####
    # Mosaic subtiles
    #####
    elif "--subtile" in sys.argv:
        from grizli.aws.visit_mosaic import run_one_subtile

        if "--nosync" in sys.argv:
            json_data["sync"] = False

        if "--noclean" in sys.argv:
            json_data["clean"] = False

        if "--restart" in sys.argv:
            json_data["append"] = False

        row = None
        for arg in sys.argv:
            if arg.startswith("--key"):
                subtile, filter = arg.split("=")[1].split(',')
                row = db.SQL(f"""
                    SELECT subtile_prefix, filter, count(*), max(status) as status
                    FROM assoc_mosaic_combine
                    WHERE subtile_prefix = '{subtile}'
                          AND filter = '{filter}'
                    GROUP BY subtile_prefix, filter
                    ORDER BY RANDOM() LIMIT 1
                """)
                if len(row) > 0:
                    row = dict(row[0])
                    print(
                        "Run subtile {arg}  ({subtile_prefix} {filter})".format(
                            arg=arg, **row
                        )
                    )

            elif arg.startswith("--filter"):
                filter = arg.split("=")[1]

                row = db.SQL(f"""
                    SELECT subtile_prefix, filter, count(*), max(status) as status
                    FROM assoc_mosaic_combine
                    WHERE status = 0
                          AND filter = '{filter}'
                    GROUP BY subtile_prefix, filter
                    ORDER BY RANDOM() LIMIT 1
                """)

                if len(row) > 0:
                    row = dict(row[0])
                else:
                    print(f"subtile: no status = 0 found for {filter}")
                    sys.exit()

        lockfile = os.path.join(WORKING_DIRECTORY, f"subtile_{THIS_HASH}.lock")

        with open(lockfile, "w") as fp:
            fp.write(time.ctime() + "\n")

        if "--fixed" in sys.argv:
            json_data["sync"] = False
            json_data["clean"] = False

            result = run_one_subtile(row="test", **json_data)
        else:
            result = run_one_subtile(row=row, **json_data)

        os.remove(lockfile)


    #####
    # Mosaic subtiles
    #####
    elif "--subtile-catalog" in sys.argv:
        from grizli.aws.visit_mosaic import make_subtile_catalog

        if "--nosync" in sys.argv:
            json_data["sync"] = False

        if "--noclean" in sys.argv:
            json_data["clean"] = False

        row = None
        for arg in sys.argv:
            if arg.startswith("--key"):
                subtile = arg.split("=")[1].split(',')[0]

                row = db.SQL(f"""
                    SELECT subtile_prefix, status
                    FROM assoc_mosaic_catalog
                    WHERE subtile_prefix = '{subtile}'
                    ORDER BY RANDOM() LIMIT 1
                """)

                if len(row) > 0:
                    row = dict(row[0])
                    print(
                        "Run subtile {arg}  ({subtile_prefix})".format(
                            arg=arg, **row
                        )
                    )
        
        if row is None:

            row = db.SQL(f"""
                SELECT subtile_prefix, status
                FROM assoc_mosaic_catalog
                WHERE status = 0
                ORDER BY RANDOM() LIMIT 1
            """)

            if len(row) > 0:
                row = dict(row[0])
            else:
                print(f"subtile: no status = 0 in assoc_mosaic_catalog")
                sys.exit()

        lockfile = os.path.join(
            WORKING_DIRECTORY, f"subtile-cat_{THIS_HASH}.lock"
        )

        with open(lockfile, "w") as fp:
            fp.write(time.ctime() + "\n")

        print("xxx", row)

        json_data['subtile_prefix'] = row['subtile_prefix']
        
        result = make_subtile_catalog(**json_data)

        os.remove(lockfile)

    #####
    # Imaging association
    #####
    elif "--assoc" in sys.argv:
        if "--fixed" in sys.argv:
            json_data["assoc_name"] = "j175356p6510_nexus-center-9263-f115w_00634"

        for arg in sys.argv:
            if arg.startswith("--assoc_name="):
                json_data["assoc_name"] = arg.split("=")[1]
            elif "--nosync" in arg:
                json_data["sync"] = False
            elif "--noclean" in arg:
                json_data["clean"] = False

        if "assoc_name" not in json_data:
            rows = db.SQL(
                "select assoc_name from assoc_table where status = 0 ORDER BY RANDOM()"
            )

            finished_file = os.path.join(WORKING_DIRECTORY, "assoc_finished.txt")
            if len(rows) == 0:
                with open(finished_file, "a") as fp:
                    fp.write(time.ctime() + "\n")

                print("Nothing to do for assoc status=0")
                sys.exit()
            else:
                if os.path.exists(finished_file):
                    os.remove(finished_file)

            json_data["assoc_name"] = rows["assoc_name"][0]

        run_one_assoc(**json_data)

    elif "--another" in sys.argv:

        another_function(**json_data)

    elif "--flask-server" in sys.argv:
        port_env = os.getenv("PORT", DEFAULT_PORT)
        port = int(port_env)
        app.run(debug=True, host="0.0.0.0", port=port)

    else:
        print("Couldn't find anything to do for {sys.argv}")
