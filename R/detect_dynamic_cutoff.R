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

# --- Generate histogram with finer binning for better detail ---
# Use much smaller bins for detailed histogram and accurate trendline
max_length <- max(lengths)

# Create finer breaks with smaller step sizes
# Fine binning: 10 bp bins up to 500 bp for very detailed view of short reads
# Medium binning: 20 bp bins from 500-2000 bp
# Coarse binning: 50 bp bins from 2000-5000 bp
# Very coarse: 100 bp bins above 5000 bp

breaks_very_fine <- seq(0, min(500, max_length), by = 10)

if (max_length > 500) {
  breaks_medium <- seq(500, min(2000, max_length), by = 20)
  breaks_seq <- c(breaks_very_fine, breaks_medium[breaks_medium > 500])
} else {
  breaks_seq <- breaks_very_fine
}

if (max_length > 2000) {
  breaks_coarse <- seq(2000, min(5000, max_length), by = 50)
  breaks_seq <- c(breaks_seq, breaks_coarse[breaks_coarse > 2000])
}

if (max_length > 5000) {
  breaks_very_coarse <- seq(5000, ceiling(max_length / 100) * 100 + 100, by = 100)
  breaks_seq <- c(breaks_seq, breaks_very_coarse[breaks_very_coarse > 5000])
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

# --- Save cutoff ---
write(dynamic_cutoff, file = cutoff_output)

# --- Save plot with log10 x-axis (properly aligned) ---
png(filename = sub("\\.txt$", ".png", cutoff_output), width = 1200, height = 700)

# Prepare data for plotting (only actual data, not baseline)
actual_x <- x_vals
actual_counts <- counts
actual_smooth <- predict(loess_fit, x_vals)

# Set up plotting area with log x-axis
par(mar = c(5, 4, 4, 2) + 0.1)

# Create the main plot with histogram data on log scale
plot(actual_x, actual_counts, type = "n", log = "x",
     main = "Read Length Histogram with Trendline and Cutoff (Log10 X-axis)",
     xlab = "Read Length (bp) - Log10 Scale",
     ylab = "Count",
     xlim = c(min(actual_x[actual_x > 0]), max(actual_x)),
     ylim = c(0, max(actual_counts) * 1.1),
     axes = FALSE)

# Add grid first (behind everything)
grid(nx = NULL, ny = NULL, col = "gray80", lty = "dotted")

# Draw histogram bars manually using rect() with log scale
bar_width_factor <- 0.8  # How much of the bin width to fill
for (i in seq_along(actual_x)) {
  if (i < length(actual_x)) {
    # Use actual bin widths from histogram
    left_edge <- actual_x[i] - (actual_x[i+1] - actual_x[i]) / 2 * bar_width_factor
    right_edge <- actual_x[i] + (actual_x[i+1] - actual_x[i]) / 2 * bar_width_factor
  } else {
    # Last bar - estimate width from previous
    width <- actual_x[i] - actual_x[i-1]
    left_edge <- actual_x[i] - width / 2 * bar_width_factor
    right_edge <- actual_x[i] + width / 2 * bar_width_factor
  }
  
  # Ensure positive values for log scale
  if (left_edge > 0 && right_edge > 0) {
    rect(left_edge, 0, right_edge, actual_counts[i],
         col = "lightblue", border = "gray")
  }
}

# Overlay trendline (now perfectly aligned with histogram)
lines(actual_x, actual_smooth, col = "blue", lwd = 3)

# Add cutoff line
abline(v = dynamic_cutoff, col = "red", lwd = 2, lty = 2)

# Add cutoff text
text(dynamic_cutoff * 1.5, max(actual_counts) * 0.9, 
     labels = paste0("Cutoff: ", round(dynamic_cutoff), " bp"),
     pos = 4, col = "red", cex = 1.2, font = 2)

# Add custom x-axis with log scale (nice round numbers)
axis_points <- c(10, 50, 100, 200, 500, 1000, 2000, 5000, 10000)
axis_points <- axis_points[axis_points >= min(actual_x[actual_x > 0]) & 
                           axis_points <= max(actual_x)]
axis(1, at = axis_points,
     labels = ifelse(axis_points >= 1000, 
                    paste0(axis_points/1000, "K"), 
                    as.character(axis_points)),
     cex.axis = 0.9)

# Add y-axis
axis(2, cex.axis = 0.9)

# Add box around plot
box()

# Add legend
legend("topright", legend = c("Histogram", "Trendline", "Cutoff"),
       col = c("lightblue", "blue", "red"), lwd = c(8, 3, 2), lty = c(1, 1, 2),
       bg = "white", cex = 0.9)

dev.off()
