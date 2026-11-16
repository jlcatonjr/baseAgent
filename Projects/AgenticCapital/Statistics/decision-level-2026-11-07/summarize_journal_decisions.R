# Private post-data summaries. Lifecycle: retain with journal-decision-analysis plan.
# Reads only validated per-run aggregates; no model fitting or confirmatory changes.
suppressPackageStartupMessages(library(tidyverse))

args <- commandArgs(trailingOnly = TRUE)
out <- if (length(args)) args[[1]] else "Projects/AgenticCapital/Statistics/decision-level-2026-11-07"
models <- c("gpt-4o-mini", "gemma-4-31b-it-deepinfra", "gemini-3.1-flash-lite", "jev-1.13", "gpt-6-luna")
paths <- file.path(out, paste0(models, ".runs.csv"))
stopifnot(all(file.exists(paths)))

run_types <- cols(
  .default = col_double(), model = col_character(), cell = col_character(),
  role = col_character(), world = col_character(), unconstrained = col_logical(),
  baseline = col_character()
)
runs <- paths |>
  map(\(path) read_csv(path, col_types = run_types, na = c("", "NA"))) |>
  list_rbind()
stopifnot(
  nrow(runs) == 2983 * 3,
  nrow(distinct(runs, model, cell, seed, role)) == nrow(runs),
  all(runs$opportunities == runs$usable + runs$unusable),
  all(runs$baseline == if_else(runs$unconstrained, "ZI-U", "ZI-C"))
)

metrics <- c(
  "unusable_rate", "claim_gap", "abs_center", "abs_center_excess", "pair_distance", "pair_excess",
  "normalized_claim", "normalized_abs_excess", "demanding_share", "conceding_share", "midpoint_share",
  "take_rate", "take_null", "take_gap"
)
B <- 4999L
summarize_metric <- function(data, metric) {
  x <- keep(data[[metric]], is.finite)
  n <- length(x)
  ci <- if (n > 1L) {
    # Keep the original bootstrap draws and matrix layout for numerical parity.
    boot <- rowMeans(matrix(x[sample.int(n, n * B, replace = TRUE)], nrow = B, byrow = TRUE))
    unname(quantile(boot, c(.025, .975), type = 7))
  } else {
    c(NA_real_, NA_real_)
  }
  tibble(
    metric = metric, runs_total = nrow(data), runs_defined = n,
    mean = if (n) mean(x) else NA_real_, sd = if (n > 1L) sd(x) else NA_real_,
    median = if (n) median(x) else NA_real_, lo95 = ci[[1]], hi95 = ci[[2]]
  )
}

counts <- runs |>
  summarise(
    runs = n(), opportunities = sum(opportunities), usable = sum(usable),
    unusable = sum(unusable), profitable_crossing_opportunities = sum(take_opps),
    .by = c(model, cell, role, baseline)
  ) |>
  arrange(model, cell, role)

# Explicit group and metric ordering preserves the seeded bootstrap stream.
set.seed(20261107)
summaries <- runs |>
  nest(.by = c(model, cell, role, baseline)) |>
  arrange(model, cell, role) |>
  mutate(statistics = map(data, \(group) {
    map(metrics, \(metric) summarize_metric(group, metric)) |> list_rbind()
  })) |>
  select(-data) |>
  unnest(statistics)
stopifnot(nrow(summaries) == 75L * length(metrics), nrow(counts) == 75L)

write_csv(runs, file.path(out, "run_summaries.csv"), na = "")
write_csv(summaries, file.path(out, "cell_summaries.csv"), na = "")
write_csv(counts, file.path(out, "coverage.csv"), na = "")
write_lines(capture.output(sessionInfo()), file.path(out, "R-sessionInfo.txt"))
message("Validated run summaries: ", nrow(runs), "; model/cell/role groups: ", nrow(counts))
summaries |>
  filter(role == "all", cell %in% c("LS-B", "LS-A"),
         metric %in% c("claim_gap", "abs_center_excess", "take_gap")) |>
  select(model, cell, metric, mean, lo95, hi95) |>
  print(n = Inf)

model_labels <- c("GPT-4o-mini", "Gemma 4 31B", "Gemini 3.1 Flash Lite", "Jev 1.13", "GPT-6-luna")
tier_labels <- c("Tier A: value/menu", "Tier B: book/consequences")
plot_data <- summaries |>
  filter(role == "all", cell %in% c("LS-A", "LS-B"), metric %in% c("claim_gap", "take_gap")) |>
  mutate(
    scale = if_else(metric == "take_gap", 100, 1),
    across(c(mean, lo95, hi95), ~ .x * scale),
    model = factor(model, levels = rev(models), labels = rev(model_labels)),
    tier = factor(cell, levels = c("LS-A", "LS-B"), labels = tier_labels),
    panel = factor(metric, levels = c("claim_gap", "take_gap"), labels = c(
      "Usable quote direction (price units)", "Profitable-crossing take gap (percentage points)"
    ))
  )
comparison <- ggplot(plot_data, aes(x = mean, y = model, colour = tier, shape = tier)) +
  geom_vline(xintercept = 0, colour = "grey65", linetype = "dashed") +
  geom_errorbar(aes(xmin = lo95, xmax = hi95), orientation = "y", width = .12,
                position = position_dodge(width = .5)) +
  geom_point(size = 2.5, position = position_dodge(width = .5)) +
  facet_wrap(vars(panel), scales = "free_x", nrow = 1) +
  scale_colour_manual(values = c("#9D4138", "#245F92"), name = NULL) +
  scale_shape_manual(values = c(16, 17), name = NULL) +
  labs(x = "Gap from the matched uniform-menu benchmark", y = NULL,
       caption = paste(
         "Symmetric no-loss cells; equal weight per run.",
         "Descriptive 95% bootstrap intervals; not simultaneous."
       )) +
  theme_minimal(base_size = 11) +
  theme(legend.position = "bottom", panel.grid.minor = element_blank(),
        strip.text = element_text(face = "bold"), plot.caption = element_text(hjust = 0))
ggsave(file.path(out, "symmetric-policy-comparison.pdf"), comparison, width = 11, height = 5.5)
