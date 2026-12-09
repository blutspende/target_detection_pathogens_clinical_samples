port_guard <- function(paths, script) {
 root <- normalizePath(file.path(dirname(script), '..'))
 python <- Sys.which('python3')
 if(!nzchar(python)) stop('Missing Python output guard; no installation')
 result <- system2(python, shQuote(c('-B', file.path(root,'scripts','validate_output_v4.py'), paths)))
 if(result != 0L) stop('Protected v4 output')
}
