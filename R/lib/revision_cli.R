revision_cli <- function(command) {
  script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
  if (length(script_arg) != 1L) stop("Use Rscript --vanilla with an explicit script")
  script <- normalizePath(sub("^--file=", "", script_arg), mustWork = TRUE)
  python <- Sys.which("python3")
  if (!nzchar(python)) stop("python3 required; no automatic installation")
  cli <- file.path(dirname(script), "..", "scripts", "revision_cli.py")
  status <- system2(python, c("-B", shQuote(cli), shQuote(command), shQuote(commandArgs(TRUE))))
  if (!identical(status, 0L)) stop("Revision utility failed with status ", status, call. = FALSE)
}
