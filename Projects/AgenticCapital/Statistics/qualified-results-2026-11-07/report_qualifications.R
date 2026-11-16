# Current-practice reporting only; retain with qualified-results-2026-11-07.
# Copies saved decisions and qualifications; does not fit or reclassify results.
suppressPackageStartupMessages(library(tidyverse))
args <- commandArgs(trailingOnly = TRUE)
repo_root <- if (length(args)) normalizePath(args[[1]], mustWork = TRUE) else normalizePath(getwd())
source_root <- file.path(repo_root, "Projects/AgenticCapital/experiment1/results/t51")
out <- file.path(repo_root, "Projects/AgenticCapital/Statistics/qualified-results-2026-11-07")
models <- c("gpt-4o-mini", "gemma-4-31b-it-deepinfra", "gemini-3.1-flash-lite", "jev-1.13", "gpt-6-luna")
cohorts <- c(1L, 1L, 3L, 1L, 2L)
targets <- list(
  "LS-B" = c("C1", "C2"), "LT-B" = c("C3", "C4"), "LL-B" = "C5", "LS-U" = "C6",
  "Tier B minus Tier A (LS-B against LS-A)" = "C7", "LS-B against the informed controls" = "C8"
)
paths <- file.path(source_root, models, "ANALYSIS.json")
analyses <- map(paths, ~ jsonlite::fromJSON(.x, simplifyVector = FALSE)) |> set_names(models)
stopifnot(all(map2_lgl(analyses, cohorts, ~ .x$cohort == .y)),
          all(map_lgl(analyses, ~ !.x$exploratory && length(.x$incomplete_cells) == 0L)))
flag <- function(x) isTRUE(x) || identical(tolower(as.character(x)), "true")

label_rows <- imap(analyses, function(a, model) {
  stopifnot(setequal(names(a$labels), names(targets)))
  imap(targets, function(contrasts, target) {
    qualifiers <- map_chr(contrasts, ~ a$robustness$labels[[.x]])
    tibble(
      model = model, cohort = a$cohort, target = target,
      source_label = a$labels[[target]], contrasts = str_c(contrasts, collapse = "/"),
      registered_temperature_zero_evidence = str_c(contrasts, ": ", qualifiers, collapse = "; "),
      sampling_note = case_when(
        model == "gpt-6-luna" ~ "No temperature-zero variant; provider-default effective temperature unverified",
        model == "jev-1.13" ~ "Decision-only profile; no temperature-zero variant; recorded argmax departure retained",
        TRUE ~ "Temperature-zero evidence is the saved primary robustness check"
      )
    )
  }) |> list_rbind()
}) |> list_rbind()

contrast_rows <- imap(analyses, function(a, model) {
  map(paste0("C", 1:8), function(contrast) {
    t0 <- a$robustness$t0_classifications[[contrast]]
    sensitivity <- a$collapse_sensitivity[[contrast]]
    tibble(
      model = model, contrast = contrast,
      core_classification = a$contrasts[[contrast]]$classification,
      temperature_zero_classification = if (is.null(t0)) NA_character_ else t0$classification,
      registered_temperature_zero_qualifier = a$robustness$labels[[contrast]],
      collapse_reported = !is.null(sensitivity),
      collapse_sensitive = if (is.null(sensitivity)) NA else flag(sensitivity$sensitive)
    )
  }) |> list_rbind()
}) |> list_rbind()

collapse_rows <- imap(analyses, function(a, model) {
  imap(a$collapse_sensitivity, function(entry, contrast) {
    parts <- if (!is.null(entry$tipping_share)) list(run = entry) else keep(entry, is.list)
    imap(parts, function(part, component) {
      tibble(model = model, contrast = contrast, component = component,
             tipping_share = part$tipping_share, probability_unseen = part$probability_unseen,
             sensitive = flag(part$sensitive))
    }) |> list_rbind()
  }) |> list_rbind()
}) |> list_rbind()

grid_rows <- imap(analyses, function(a, model) {
  g <- a$side_runs$finer_grid
  tibble(model = model, spacing_5_difference = g$d_spacing_5, spacing_1_difference = g$d_spacing_1,
         point_agreement = g$agree, diagnostic_runs = g$runs, scope = g$note)
}) |> list_rbind()
stopifnot(nrow(label_rows) == 30L, nrow(contrast_rows) == 40L, nrow(collapse_rows) == 7L,
          nrow(grid_rows) == 5L, all(grid_rows$diagnostic_runs == 30L),
          all(collapse_rows$sensitive == (collapse_rows$probability_unseen >= .05)))
write_csv(label_rows, file.path(out, "primary_qualified_labels.csv"), na = "")
write_csv(contrast_rows, file.path(out, "primary_contrast_qualifications.csv"), na = "")
write_csv(collapse_rows, file.path(out, "primary_collapse_components.csv"), na = "")
write_csv(grid_rows, file.path(out, "finer_grid_qualifications.csv"), na = "")
write_lines(capture.output(sessionInfo()), file.path(out, "R-sessionInfo.txt"))
label_rows |>
  filter(target %in% c("LS-B", "LT-B", "LL-B")) |>
  select(model, target, source_label) |>
  print(n = Inf)
