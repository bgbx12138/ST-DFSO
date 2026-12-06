package Navigation.benchmark;

import Navigation.Navigation3D.HybridFSA3D;
import Navigation.Navigation3D.Normalization.ObjectiveWeights;
import Navigation.Navigation3D.fsa.*;
import Navigation.model.GridPoint;
import Navigation.object.NavigationConfig;
import com.fasterxml.jackson.databind.*;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;

/** Isolated runner for the unified stage-29 seven-variant ablation study. */
public final class AblationRunner33 {
    static final ObjectMapper J = new ObjectMapper().enable(SerializationFeature.INDENT_OUTPUT);
    static final List<String> VALID_ARMS = Arrays.asList(
        "OFF_SF", "MINUS_LL", "MINUS_AV", "MINUS_FG", "MINUS_ER", "CORE",
        "MINUS_PERSONAL", "MINUS_SHARED", "MINUS_WAVE_INIT", "MINUS_EARLY_INSP", "MINUS_EARLY_BOTH"
    );

    static void need(boolean x, String s) {
        if (!x) throw new IllegalStateException(s);
    }

    static void near(double x, double y, String s) {
        need(Double.isFinite(x) && Double.isFinite(y) && Math.abs(x - y) <= 1e-7 * Math.max(1, Math.abs(y)), s);
    }

    static Map<String, String> loaded() throws Exception {
        Map<String, String> out = new LinkedHashMap<>();
        for (String name : new String[]{
            "Navigation.benchmark.AblationRunner33",
            "Navigation.benchmark.CommonCandidateObservation337",
            "Navigation.benchmark.BenchmarkLauncher",
            "Navigation.benchmark.PathEvaluator",
            "Navigation.benchmark.ExternalRun166",
            "Navigation.benchmark.ExternalEvaluationScope251",
            "Navigation.benchmark.ClockBridge164",
            "Navigation.Navigation3D.HybridFSA3D",
            "Navigation.Navigation3D.MotionSeed",
            "Navigation.Navigation3D.SectionSearch",
            "Navigation.Navigation3D.WaypointTrial",
            "Navigation.Navigation3D.fsa.CandidateEvaluation217",
            "Navigation.Navigation3D.fsa.IntegrationAudit",
            "Navigation.Navigation3D.fsa.ResearchResponsePort",
            "Navigation.Navigation3D.VoyageSpeedModel"
        }) {
            Class<?> c = Class.forName(name, false, AblationRunner33.class.getClassLoader());
            try (java.io.InputStream in = c.getResourceAsStream("/" + name.replace('.', '/') + ".class")) {
                if (in == null) throw new IllegalStateException("LOADED33_CLASS_MISSING:" + name);
                StringBuilder h = new StringBuilder();
                for (byte b : MessageDigest.getInstance("SHA-256").digest(in.readAllBytes())) {
                    h.append(String.format("%02x", b & 255));
                }
                out.put(name, h.toString());
            }
        }
        return out;
    }

    static Map<String, Object> audit(PathEvaluator p, List<GridPoint> route, double max) throws Exception {
        Map<String, Object> a = AvailabilityLauncher211.audit(p, route);
        if (!Boolean.TRUE.equals(a.get("complete")) || !Boolean.TRUE.equals(a.get("practical"))) {
            PaidFailureAudit416.write("ABLATION33_COMPLETE_PRACTICAL", a, route);
        }
        need(Boolean.TRUE.equals(a.get("complete")) && Boolean.TRUE.equals(a.get("practical")), "ABLATION33_COMPLETE_PRACTICAL");
        String[] names = {"TIME", "FUEL", "SAFETY_DENSITY", "SAFETY_EXPOSURE", "COMPOSITE"};
        String[] keys = {"time_hours", "fuel_j", "risk_density", "risk_total", "composite"};
        Map<String, Object> nativeGoals = new LinkedHashMap<>();
        for (int i = 0; i < names.length; i++) {
            HybridFSA3D.ObjectiveMode g = HybridFSA3D.ObjectiveMode.valueOf(names[i]);
            double v = p.evaluateStrict(route, g, g == HybridFSA3D.ObjectiveMode.COMPOSITE ? BenchmarkLauncher.COMPOSITE_W : null, p.getRouteGraph(), max);
            near(v, ((Number) a.get(keys[i])).doubleValue(), "ABLATION33_FIVE_GOAL_" + names[i]);
            nativeGoals.put(names[i], v);
        }
        a.put("native_five_goal_match", true);
        a.put("native_five_goal_costs", nativeGoals);
        return a;
    }

    public static Map<String, Object> configureAblation(HybridFSA3D f, String arm, boolean earlyInspection) throws Exception {
        need(VALID_ARMS.contains(arm), "INVALID_ABLATION33_ARM:" + arm);
        // Start from identical frozen OFF_SF configuration (LOCAL_PROGRESS, legal candidates, segment LL, complete-cycle AV, arclength FG, reachable ER)
        AvailabilityLauncher211.configure(f, "OFF_SF");

        boolean core = "CORE".equals(arm);
        boolean ll = !core && !"MINUS_LL".equals(arm);
        boolean av = !core && !"MINUS_AV".equals(arm);
        boolean fg = !core && !"MINUS_FG".equals(arm);
        boolean er = !core && !"MINUS_ER".equals(arm);
        boolean personal = !"MINUS_PERSONAL".equals(arm);
        boolean shared = !"MINUS_SHARED".equals(arm);

        f.setEnableLateralLine(ll)
         .setEnableAdaptiveVision(av)
         .setEnableSwarmFusion(false)
         .setEnableScatteredForaging(fg)
         .setEnableForagingImitation(fg)
         .setEnableForagingExploration(fg)
         .setEnableEscapeResponse(er)
         .setEnablePreyInspection(er)
         .setEnablePersonalSegmentPreference(personal)
         .setEnableSharedSegmentPreference(shared);
        f.setEarlyInspection(earlyInspection);

        Map<String, Object> flags = AvailabilityLauncher211.flags(f);
        flags.put("earlyInspection", earlyInspection);
        if (earlyInspection) flags.put("earlyInspectionEveryPricedRoutes", 8);
        flags.put("enablePersonalSegmentPreference", f.isEnablePersonalSegmentPreference());
        flags.put("enableSharedSegmentPreference", f.isEnableSharedSegmentPreference());
        flags.put("pilotRegions", System.getProperty("pilot.regions", "off"));
        flags.put("ablationArm", arm);
        return flags;
    }

    public static void main(String[] args) throws Exception {
        Map<String, String> o = new HashMap<>();
        for (int i = 0; i < args.length; i += 2) {
            need(i + 1 < args.length && args[i].startsWith("--") && o.put(args[i].substring(2), args[i + 1]) == null, "OPTIONS33");
        }
        String scene = o.get("scenario"), algorithm = o.get("algorithm"), arm = o.get("arm"), runId = o.get("run-id"), goalName = o.get("objective");
        boolean earlyInspection = "true".equals(o.get("early-inspection"));
        String pilotRegions = System.getProperty("pilot.regions", "off");
        need("FSA_SELECTED".equals(algorithm), "ABLATION33_FSA_ONLY");
        need(VALID_ARMS.contains(arm), "ABLATION33_ARM");
        boolean expectedEarly = !("MINUS_EARLY_INSP".equals(arm) || "MINUS_EARLY_BOTH".equals(arm));
        String expectedRegions = ("MINUS_WAVE_INIT".equals(arm) || "MINUS_EARLY_BOTH".equals(arm)) ? "off" : "wave";
        need(earlyInspection == expectedEarly, "ABLATION33_EARLY_INSPECTION_MISMATCH:" + arm);
        need(expectedRegions.equals(pilotRegions), "ABLATION33_PILOT_REGIONS_MISMATCH:" + arm + "=" + pilotRegions);
        need(Arrays.asList("TIME", "FUEL", "SAFETY_DENSITY", "SAFETY_EXPOSURE", "COMPOSITE").contains(goalName), "RISK_GOALS33");
        need("false".equals(System.getProperty("nav220.screen")), "COMMON33_SCREEN_FALSE");

        Path out = Paths.get(o.get("output"));
        Files.createDirectory(out);
        long random = Long.parseLong(o.get("seed")), cap = Long.parseLong(o.get("subsegments")), millis = Long.parseLong(o.get("millis"));
        int population = Integer.parseInt(o.get("population")), iterations = Integer.parseInt(o.get("iterations"));

        BenchmarkLauncher.Scenario chosen = null;
        for (BenchmarkLauncher.Scenario s : BenchmarkLauncher.SCENARIOS) {
            if (s.id.equals(scene)) chosen = s;
        }
        need(chosen != null, "SCENE33");

        NavigationConfig cfg = BenchmarkLauncher.buildConfig(chosen);
        cfg.showVisualization = false;
        cfg.enableCompositeNormalization = true;
        cfg.enableCompositeTimeNormalization = true;
        cfg.enableCompositeFuelNormalization = true;
        cfg.enableCompositeShipClassCorrection = true;
        cfg.enableCompositeSafetyNormalization = false;
        need(Math.abs(cfg.shipParameters.shipLength - 142) < 1e-7
                && Math.abs(cfg.shipParameters.shipWidth - 19.06) < 1e-7
                && Math.abs(cfg.shipParameters.shipDraft - 6.15) < 1e-7
                && Math.abs(cfg.shipParameters.shipDisplacement - 8431.8) < 1e-7
                && Math.abs(cfg.shipParameters.shipSpeed * .5144 - 9.256149419710122) < 1e-10, "VESSEL33");
        J.writeValue(out.resolve("actual_config.json").toFile(), cfg);

        List<GridPoint> seed = Arrays.asList(J.readValue(Paths.get(o.get("seed-json")).toFile(), GridPoint[].class));
        FullRouteAudit211.configure(seed);
        System.setProperty("nav211.searchMillis", Long.toString(millis));
        CandidateEvaluation217.reset();
        CandidateScreen220.reset();
        AvailabilityLauncher211.mark("SEED_AUDIT");

        HybridFSA3D.ObjectiveMode goal = HybridFSA3D.ObjectiveMode.valueOf(goalName);
        ObjectiveWeights weights = goal == HybridFSA3D.ObjectiveMode.COMPOSITE ? BenchmarkLauncher.COMPOSITE_W : null;
        double kappa = scene.equals("S6") ? 1.5 : 2.0;

        try (PathEvaluator raw = new PathEvaluator(cfg)) {
            List<GridPoint> dense = Arrays.asList(J.readValue(Paths.get("config/seed_routes/" + scene + ".json").toFile(), GridPoint[].class));
            List<GridPoint> generatedSeed = new HybridFSA3D(cfg).pilotSimplify(dense, IntegrationAudit.context(raw));
            need(generatedSeed.equals(seed), "PILOT_COMMON_SIMPLIFIED_SEED");
            J.writeValue(out.resolve("simplified_seed_witness.json").toFile(), generatedSeed);

            double max = raw.configureDistanceBudgetFromSeed(seed, kappa);
            Map<String, Object> before = audit(raw, seed, max);
            double seedCost = ((Number) ((Map) before.get("native_five_goal_costs")).get(goalName)).doubleValue();
            J.writeValue(out.resolve("seed_audit.json").toFile(), before);
            J.writeValue(out.resolve("seed_points.json").toFile(), seed);

            FsaContext context = IntegrationAudit.context(raw);
            String revision = ComponentProcessProvider211.CURRENT.revision;
            String normalizer = ExternalEvaluationScope251.normalizerFingerprint(context, BenchmarkLauncher.COMPOSITE_W);
            Map<String, String> ids = new TreeMap<>();
            ids.put("vessel", ExternalEvaluationScope251.vesselFingerprint(cfg));
            ids.put("scenario", scene);
            ids.put("environment", o.get("environment-sha"));
            ids.put("graph", o.get("graph-sha"));
            ids.put("seed_route", o.get("route-sha"));
            ids.put("run", runId);
            ids.put("supply", o.get("supply-sha"));
            ids.put("normalizer", normalizer);
            ids.put("evaluator", o.get("evaluator-sha"));

            ExternalRun166 run = new ExternalRun166(cap, millis, seedCost);
            CommonCandidateObservation337 observed = CommonCandidateObservation337.open(seed, seedCost, run.ledger, context);
            ClockBridge164 bridge = ClockBridge164.capture();
            String typedStop = null;
            Map<String, Object> fsaFlags = null;

            try {
                HybridFSA3D f = new HybridFSA3D(cfg)
                        .setObjectiveMode(goal)
                        .setObjectiveWeights(weights)
                        .setPopulationSize(population)
                        .setMaxIterations(iterations)
                        .setThreadPoolSize(1)
                        .setBaseSeed(random)
                        .setSeedPath(seed)
                        .setRouteDistanceBudgetMultiplier(kappa)
                        .setSearchWorkLedger(run.ledger)
                        .setV5ExperimentContract(true)
                        .setImprovementWallMillis(millis)
                        .setMeasureSearchCpu(true);
                fsaFlags = configureAblation(f, arm, earlyInspection);
                AvailabilityLauncher211.mark("SEARCH_EXECUTE");
                try {
                    f.execute();
                } catch (Exception error) {
                    TruthBudgetStop211 stop = TruthBudgetStop211.find(error);
                    boolean noBest = f.getBestPath() == null || f.getBestPath().size() < 2 || !Double.isFinite(f.getBestCost()) || f.getBestCost() >= 1e17;
                    boolean stopped = run.ledger.snapshot().edgeSubsegmentAttempts >= cap || run.ledger.elapsedWallNanos() >= millis * 1000000L;
                    if (stop != null) {
                        typedStop = stop.getMessage();
                        need(typedStop != null && !typedStop.trim().isEmpty(), "EMPTY_TYPED33_STOP_REASON");
                    } else if (noBest && stopped && "HybridFSA3D \u672a\u627e\u5230\u53ef\u884c\u8def\u5f84".equals(error.getMessage())) {
                        typedStop = "ORIGINAL_AVAILABILITY211_RESOURCE_SEED_FALLBACK";
                    } else {
                        throw error;
                    }
                }
            } finally {
                run.ledger.setActive(false);
                observed.close();
                bridge.write(out.resolve("search_clock164.json"), run.ledger);
                J.writeValue(out.resolve("common_observations.json").toFile(), observed.snapshot());
            }

            AvailabilityLauncher211.mark("FINAL_AUDIT");
            List<GridPoint> route = observed.bestRoute();
            Map<String, Object> after = audit(raw, route, max);
            double objective = ((Number) ((Map) after.get("native_five_goal_costs")).get(goalName)).doubleValue();
            near(objective, observed.bestCost(), "COMMON33_FINAL_CHAMPION");
            need(objective <= seedCost + 1e-8 * Math.max(1, seedCost), "COMMON33_SEED_GUARD");

            Map<String, Object> report = new LinkedHashMap<>();
            report.put("voyage_speed_model", Navigation.Navigation3D.VoyageSpeedModel.MODEL);
            report.put("scenario", scene);
            report.put("objective", goalName);
            report.put("algorithm", algorithm);
            report.put("final_arm", arm);
            report.put("flags", fsaFlags);
            report.put("seed", random);
            report.put("run_id", runId);
            report.put("seed_cost", seedCost);
            report.put("external_cost", objective);
            report.put("audit", after);
            report.put("ship", cfg.shipParameters);
            report.put("work", run.ledger.snapshot());
            report.put("screen", false);
            report.put("typed_fsa_stop", typedStop);
            report.put("candidate_evaluations217", CandidateEvaluation217.snapshot());
            report.put("normalizer_sha256", normalizer);
            report.put("config_sha256", ExternalEvaluationScope251.configFingerprint(cfg));
            report.put("identity_fields", ids);
            report.put("provider_revision", revision);
            report.put("loaded_class_sha256", loaded());
            report.put("ablation_scope", "Unified stage-29 CB ablation (all 7 variants retain earlyInspection=true and pilot.regions=wave)");
            J.writeValue(out.resolve("report.json").toFile(), report);
            J.writeValue(out.resolve("result_points.json").toFile(), route);
            AvailabilityLauncher211.mark("DONE");
            System.out.println("ABLATION33_COMPLETE " + out);
        }
    }
}
