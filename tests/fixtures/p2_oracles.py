from fractions import Fraction as F

def synthetic_checks():
    checks = {}

    def test(name, ok):
        assert ok, name
        checks[name] = True

    # Predicate fixtures only; these coordinate vectors are not cohort estimates.
    p2 = dict(recall=F("0.50"), B0=F("0.20"), Boff=F("0.50"),
              Boff45=F("0.40"), Bcohort=F("0.45"), cohort_PPV=F("0.90"))
    epi = dict(recall=F("0.60"), B0=F("0.10"), Boff=F("0.80"),
               Boff45=F("0.70"), Bcohort=F("0.65"), cohort_PPV=F("0.85"))
    r = row(p2, epi, "B0")
    test("R1_witness_named_B0_true_full_false", r["named"] is True and r["full"]["weak"] is False and r["verdict"] == COUNTEREXAMPLE)
    test("R1_delta_signs_P2_minus_EPI", p2["recall"] - epi["recall"] < 0 and p2["B0"] - epi["B0"] > 0)
    for axis in AXES:
        r = row(p2, p2, axis)
        test("exact_equality_" + axis, r["named"] is True and r["full"]["weak"] is True and r["full"]["strict"] is False)
        isolated = dict(epi, B0=F("0.40"))
        isolated[axis] = p2[axis] / 2
        r = row(p2, isolated, axis)
        test("independent_axis_" + axis, r["named"] is True and r["full"]["weak"] is False and r["verdict"] == COUNTEREXAMPLE)
        for side in ("p2", "epi"):
            for key in ("recall", axis):
                left, right = dict(p2), dict(epi)
                (left if side == "p2" else right)[key] = None
                r = row(left, right, axis)
                test("undefined_" + side + "_" + key + "_axis_" + axis,
                     r["named"] is None and r["named_verdict"] == NA and r["verdict"] == NA)
    for side in ("p2", "epi"):
        left, right = dict(p2), dict(epi)
        (left if side == "p2" else right)["cohort_PPV"] = None
        r = row(left, right, "B0")
        test("undefined_" + side + "_PPV_preserves_named_counterexample",
             r["named"] is True and r["verdict"] == COUNTEREXAMPLE and r["full_verdict"] == NA)
        test("undefined_" + side + "_PPV_cannot_cancel_aggregate_counterexample", grid_coverage([r]) == "counterexample")
    better = dict(p2, recall=F("0.60"), B0=F("0.10"), Boff45=F("0.80"))
    r = row(p2, better, "Boff45")
    test("full_counterexample_additional_to_false_named_axis",
         r["named"] is False and r["named_verdict"] == NO_COUNTEREXAMPLE and r["full"]["weak"] is True and r["verdict"] == COUNTEREXAMPLE)
    r = row(dict(p2, Boff45=None), better, "Boff45")
    test("undefined_named_axis_with_independently_visible_full_counterexample",
         r["named_verdict"] == NA and r["verdict"] == NA and r["full_verdict"] == COUNTEREXAMPLE)
    r = row(p2, dict(epi, Boff=None, cohort_PPV=None), "B0")
    test("missing_unrelated_safety_coordinates_do_not_cancel_named", r["named"] is True and r["full_verdict"] == NA)
    empty = dict.fromkeys(p2, F(0))
    empty["cohort_PPV"] = None
    r = row(empty, empty, "Bcohort")
    test("empty_calls_named_equality_PPVs_undefined", r["named"] is True and r["full_verdict"] == NA and r["verdict"] == COUNTEREXAMPLE)
    test("lower_comparator_recall_no_named_counterexample", named(p2, dict(epi, recall=F("0.49")), "B0") is False)
    test("higher_comparator_burden_no_named_counterexample", named(p2, dict(epi, B0=F("0.21")), "B0") is False)
    epsilon = F(1, 10**30)
    test("exact_rational_no_recall_tolerance", named(p2, dict(epi, recall=p2["recall"] - epsilon), "B0") is False)
    test("exact_rational_no_burden_tolerance", named(p2, dict(epi, B0=p2["B0"] + epsilon), "B0") is False)
    worse = dict(p2, recall=F("0.40"), B0=F("0.30"))
    r = row(p2, worse, "B0")
    test("coarse_nondominance_is_not_curve_superiority", r["verdict"] == NO_COUNTEREXAMPLE)
    r = row(p2, dict(worse, cohort_PPV=None), "B0")
    test("undefined_full_coordinate_cannot_pass_unrestricted_coverage", r["named"] is False and grid_coverage([r]) == NA)
    anchor_only_pass = True  # Explicitly hypothetical, no original-anchor data.
    r = row(p2, epi, "B0")
    unrestricted_pass = anchor_only_pass and grid_coverage([r]) == "complete_without_observed_counterexample_no_curve_superiority"
    test("counterexample_blocks_otherwise_favorable_anchor_only", anchor_only_pass and not unrestricted_pass)

    # Four small paired design draws exercise quantile/sign conventions only.
    def interval(point, values):
        v = sorted(x for x in values if x is not None)
        return (None, None) if point is None or not v else (v[(len(v)-1)//40], v[39*(len(v)-1)//40])
    left, right = list(map(F, [0, 0, 1, 1])), list(map(F, [0, 1, 0, 1]))
    paired = interval(F(0), [a-b for a, b in zip(left, right)])
    marginal = tuple(a-b for a, b in zip(interval(F(0), left), interval(F(0), right)))
    test("paired_difference_CI_not_marginal_bound_subtraction", paired == (F(-1), F(0)) and paired != marginal)
    test("undefined_point_has_null_CI_bounds", interval(None, [F(0), F(1)]) == (None, None))
    return checks
