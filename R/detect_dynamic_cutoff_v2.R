#!/usr/bin/env Rscript

# --- Parse command line arguments ---
args <- commandArgs(trailingOnly = TRUE)
fasta_file <- args[1]
cutoff_output <- args[2]

# --- Function to extract read lengths from a FASTA file ---
get_fasta_read_lengths <- function(file_path) {
  lines <- readLines(file_path)
  read_lengths <- c()
  seq_accum <- ""
  for (line in lines) {
    if (startsWith(line, ">")) {
      if (nchar(seq_accum) > 0) {
        read_lengths <- c(read_lengths, nchar(seq_accum))
        seq_accum <- ""
      }
    } else {
      seq_accum <- paste0(seq_accum, line)
    }
  }
  if (nchar(seq_accum) > 0) {
    read_lengths <- c(read_lengths, nchar(seq_accum))
  }
  return(read_lengths)
}

# --- Get read lengths from FASTA ---
lengths_all <- get_fasta_read_lengths(fasta_file)
lengths <- lengths_all[lengths_all <= 10000]

if (length(lengths) == 0) {
  stop("No read lengths ≤ 10,000 bp found. Cannot compute histogram.")
}

# --- Generate histogram with adaptive binning for long tail ---
# Use smaller bins for short reads, larger bins for long tail
max_length <- max(lengths)

# Create adaptive breaks: fine binning up to 2000bp, coarser for tail
breaks_fine <- seq(0, min(2000, max_length), by = 50)
if (max_length > 2000) {
  # Ensure breaks_coarse starts right after breaks_fine ends and extends beyond max_length
  breaks_coarse <- seq(2000, ceiling(max_length / 200) * 200 + 200, by = 200)
  # Remove duplicate at 2000
  breaks_seq <- c(breaks_fine, breaks_coarse[breaks_coarse > 2000])
} else {
  breaks_seq <- breaks_fine
}

# Ensure the breaks span the entire range
if (max(breaks_seq) < max_length) {
  breaks_seq <- c(breaks_seq, max_length + 1)
}

hist_data <- hist(lengths, breaks = breaks_seq, plot = FALSE)
x_vals <- hist_data$mids
counts <- hist_data$counts

# --- Add artificial baseline points to force flat start ---
# Add 3-5 baseline points before the data starts with minimal counts
baseline_x <- seq(max(10, min(x_vals) - 150), min(x_vals) - 10, length.out = 5)
baseline_counts <- rep(min(counts[counts > 0]) * 0.1, length(baseline_x))

# Combine baseline with actual data
x_vals_extended <- c(baseline_x, x_vals)
counts_extended <- c(baseline_counts, counts)

# --- Fit a smooth trendline using loess on extended data ---
loess_fit <- loess(counts_extended ~ x_vals_extended, span = 0.2)
smooth_counts <- predict(loess_fit, x_vals_extended)

# --- Compute second derivative to find turning points (inflection points) ---
# First derivative (slope)
first_deriv <- diff(smooth_counts)
# Second derivative (change in slope)
second_deriv <- diff(first_deriv)

# Find where second derivative changes sign (turning points)
# We look for transitions from negative to positive (local minimum in slope = turning point)
sign_changes <- which(diff(sign(second_deriv)) != 0)

# Get the first turning point (skip baseline points)
baseline_skip <- length(baseline_x) + 2  # Account for diff operations
valid_sign_changes <- sign_changes[sign_changes > baseline_skip]

if (length(valid_sign_changes) > 0) {
  # Add 2 because we lost 2 indices from double diff
  first_turning_idx <- valid_sign_changes[1] + 2
  dynamic_cutoff <- x_vals_extended[first_turning_idx]
} else {
  # Fallback: use maximum count position (skip baseline)
  max_count_idx <- which.max(counts_extended[(length(baseline_x)+1):length(counts_extended)]) + length(baseline_x)
  dynamic_cutoff <- x_vals_extended[max_count_idx]
}

# --- Adjust cutoff if it's < 200 ---
if (dynamic_cutoff < 200) {
  total_reads <- length(lengths)
  reads_above_200 <- sum(lengths >= 200)
  retention_ratio <- reads_above_200 / total_reads
  if (retention_ratio >= 0.2) {
    dynamic_cutoff <- 200
  }
}

# --- Save cutoff ---
write(dynamic_cutoff, file = cutoff_output)

# --- Save plot with log10 x-axis ---
png(filename = sub("\\.txt$", ".png", cutoff_output), width = 1200, height = 700)

# Prepare data for plotting (only actual data, not baseline)
actual_x <- x_vals
actual_counts <- counts
actual_smooth <- predict(loess_fit, x_vals)

# Create log10-transformed x values (avoid log(0))
x_vals_log <- log10(x_vals + 1)
x_range_log <- range(x_vals_log)

# Plot histogram bars on log scale
par(mar = c(5, 4, 4, 2) + 0.1)
barplot(actual_counts, names.arg = round(actual_x), col = "lightblue", border = "gray",
        main = "Read Length Histogram with Trendline and Cutoff (Log10 X-axis)",
        xlab = "", ylab = "Count", las = 2, cex.names = 0.5, space = 0)

# Add x-axis label
mtext("Read Length (bp) - Log10 Scale", side = 1, line = 3.5)

# Overlay trendline
par(new = TRUE)
plot(x_vals, actual_smooth, type = "l", col = "blue", lwd = 3,
     log = "x", axes = FALSE, xlab = "", ylab = "", 
     xlim = range(x_vals), ylim = range(actual_counts))

# Add cutoff line
abline(v = dynamic_cutoff, col = "red", lwd = 2, lty = 2)

# Add cutoff text
cutoff_log_pos <- log10(dynamic_cutoff + 1)
text(dynamic_cutoff * 1.5, max(actual_counts) * 0.9, 
     labels = paste0("Cutoff: ", round(dynamic_cutoff), " bp"),
     pos = 4, col = "red", offset = 0.5, cex = 1.2, font = 2)

# Add custom x-axis with log scale
axis(1, at = c(10, 50, 100, 200, 500, 1000, 2000, 5000, 10000),
     labels = c("10", "50", "100", "200", "500", "1K", "2K", "5K", "10K"),
     cex.axis = 0.8)

# Add legend
legend("topright", legend = c("Histogram", "Trendline (with baseline)", "Cutoff"),
       col = c("lightblue", "blue", "red"), lwd = c(8, 3, 2), lty = c(1, 1, 2),
       bg = "white", cex = 0.9)

# Add grid for better readability
grid(nx = NULL, ny = NULL, col = "gray80", lty = "dotted")

dev.off()
