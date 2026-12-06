package Navigation.benchmark;

import Navigation.Navigation3D.HybridFSA3D;
import Navigation.Navigation3D.fsa.IntegrationAudit;
import Navigation.model.GridPoint;
import Navigation.object.NavigationConfig;

import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.List;

/** Produce the common initial route from the supplied waypoints before any algorithm searches. */
public final class PrepareInitialRoute {
    private PrepareInitialRoute() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException("Expected a scenario ID, input route and output path.");
        }
        BenchmarkLauncher.Scenario scenario = Arrays.stream(BenchmarkLauncher.SCENARIOS)
                .filter(s -> s.id.equals(args[0])).findFirst()
                .orElseThrow(() -> new IllegalArgumentException("Unknown scenario: " + args[0]));
        NavigationConfig config = BenchmarkLauncher.buildConfig(scenario);
        config.showVisualization = false;
        // This step uses the navigation grid and obstacle mask to simplify the supplied path.
        config.enableCompositeNormalization = false;
        List<GridPoint> supplied = Arrays.asList(
                NativeFinalRunner351.J.readValue(Path.of(args[1]).toFile(), GridPoint[].class));
        try (PathEvaluator evaluator = new PathEvaluator(config)) {
            List<GridPoint> initial = new HybridFSA3D(config).pilotSimplify(supplied, IntegrationAudit.context(evaluator));
            try (OutputStream out = Files.newOutputStream(Path.of(args[2]), StandardOpenOption.CREATE_NEW)) {
                NativeFinalRunner351.J.writeValue(out, initial);
            }
        }
    }
}
