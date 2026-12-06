package Navigation.benchmark;

import java.nio.file.*;
import java.util.*;
import Navigation.model.GridPoint;
import Navigation.object.NavigationConfig;
import Navigation.Navigation3D.fsa.FullRouteAudit211;

/** Read-only replay of supplied geometries with an explicitly dated field set. */
public final class WeatherRouteAudit {
    public static void main(String[] args) throws Exception {
        String scene = args[0], date = args[1];
        Path input = Paths.get(args[2]), output = Paths.get(args[3]);
        BenchmarkLauncher.Scenario source = Arrays.stream(BenchmarkLauncher.SCENARIOS)
            .filter(s -> s.id.equals(scene)).findFirst().orElseThrow(IllegalArgumentException::new);
        NavigationConfig cfg = BenchmarkLauncher.buildConfig(source);
        cfg.navigationDate = date;
        cfg.showVisualization = false;
        cfg.enableCompositeNormalization = true;
        cfg.enableCompositeTimeNormalization = true;
        cfg.enableCompositeFuelNormalization = true;
        cfg.enableCompositeShipClassCorrection = true;
        cfg.enableCompositeSafetyNormalization = false;
        Files.createDirectories(output);
        NativeFinalRunner351.J.writeValue(output.resolve("actual_config.json").toFile(), cfg);
        GridPoint[] initial = NativeFinalRunner351.J.readValue(Paths.get(System.getProperty("pilot.simplifiedSeed")).toFile(),GridPoint[].class);
        List<GridPoint> seed = Arrays.asList(initial);
        FullRouteAudit211.configure(seed);
        try (PathEvaluator evaluator = new PathEvaluator(cfg); DirectoryStream<Path> paths = Files.newDirectoryStream(input,"*.json")) {
            double max = evaluator.configureDistanceBudgetFromSeed(seed,scene.equals("S6") ? 1.5 : 2.);
            for (Path candidate : paths) {
                List<GridPoint> route = Arrays.asList(NativeFinalRunner351.J.readValue(candidate.toFile(),GridPoint[].class));
                Path failure = output.resolve("rejected_"+candidate.getFileName());
                System.setProperty("nav416.failureEvidence",failure.toString());
                try {
                    Map<String,Object> audit = NativeFinalRunner351.audit(evaluator,route,max);
                    NativeFinalRunner351.J.writeValue(output.resolve(candidate.getFileName()).toFile(),audit);
                } catch (IllegalStateException e) {
                    if (!"NATIVE337_COMPLETE_PRACTICAL".equals(e.getMessage()) || !Files.exists(failure)) throw e;
                }
            }
        }
    }
}

