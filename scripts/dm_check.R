# Independent Diebold-Mariano check (forecast::dm.test, absolute-error loss, one-step, two-sided).
# Usage: Rscript scripts/dm_check.R <csv with columns err_a,err_b>   Positive statistic: forecast A has the larger error.
suppressMessages(library(forecast))
x <- read.csv(commandArgs(trailingOnly = TRUE)[1])
r <- dm.test(x$err_a, x$err_b, alternative = "two.sided", h = 1, power = 1)
cat(sprintf("R_DM_stat=%.6f R_DM_p=%.6f n=%d\n", r$statistic, r$p.value, nrow(x)))
