#!/bin/sh
set -e
R=/opt/ejabberd-26.09
E=$(echo $R/erts-*)
BOOT=$(echo $R/releases/*/start_clean.boot)
BINDIR=$E/bin ROOTDIR=$R EMU=beam PROGNAME=erl $E/bin/erlexec -boot "${BOOT%.boot}" -boot_var RELEASE_LIB $R/lib \
  -noshell -eval 'case compile:file("'"$1"'", [{outdir, "'"$2"'"}, report, warnings_as_errors]) of {ok, _} -> halt(0); _ -> halt(1) end.'
