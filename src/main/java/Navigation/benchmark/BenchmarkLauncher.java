package Navigation.benchmark;
import Navigation.Navigation3D.Normalization.ObjectiveWeights;
import Navigation.object.*;
import java.nio.file.Paths;

/** Shared scenario and vessel configuration for the paper experiments. */
public final class BenchmarkLauncher {
    static final class Scenario {
        final String id, name, dataFolder, navDate;
        final double startLat, startLon, endLat, endLon, depHour;
        final double latMin, latMax, lonMin, lonMax;
        final int nx, ny, startX, startY, endX, endY;

        Scenario(String id, String name, String dataFolder, String navDate,
                 double slat, double slon, double elat, double elon, double depH,
                 double latMin, double latMax, double lonMin, double lonMax,
                 int nx, int ny) {
            this.id = id; this.name = name; this.dataFolder = dataFolder;
            this.navDate = navDate; this.depHour = depH;
            this.startLat = slat; this.startLon = slon;
            this.endLat = elat; this.endLon = elon;
            this.latMin = latMin; this.latMax = latMax;
            this.lonMin = lonMin; this.lonMax = lonMax;
            this.nx = nx; this.ny = ny;
            // Grid start/end: 1-based → need to set in config
            // For now, let the grid start/end be auto-calculated from lat/lon mapping
            this.startX = (int)Math.round((slon - lonMin) / (lonMax - lonMin) * (nx - 1)) + 1;
            this.startY = (int)Math.round((slat - latMin) / (latMax - latMin) * (ny - 1)) + 1;
            this.endX   = (int)Math.round((elon - lonMin) / (lonMax - lonMin) * (nx - 1)) + 1;
            this.endY   = (int)Math.round((elat - latMin) / (latMax - latMin) * (ny - 1)) + 1;
        }
    }

    static final Scenario[] SCENARIOS = {
        new Scenario("R01_JUL25_A","R01_JUL25_A","R01_JUL25_A","20250713",51,-11,33.75,-8.25,12,33,52,-13,-7,73,229),
        new Scenario("R01_JUL25_B","R01_JUL25_B","R01_JUL25_B","20250721",51,-11,33.75,-8.25,12,33,52,-13,-7,73,229),
        new Scenario("R01_JUL25_C","R01_JUL25_C","R01_JUL25_C","20250729",51,-11,33.75,-8.25,12,33,52,-13,-7,73,229),
        new Scenario("R01_SEP25_A","R01_SEP25_A","R01_SEP25_A","20250913",51,-11,33.75,-8.25,12,33,52,-13,-7,73,229),
        new Scenario("R01_SEP25_B","R01_SEP25_B","R01_SEP25_B","20250921",51,-11,33.75,-8.25,12,33,52,-13,-7,73,229),
        new Scenario("R01_SEP25_C","R01_SEP25_C","R01_SEP25_C","20250929",51,-11,33.75,-8.25,12,33,52,-13,-7,73,229),
        new Scenario("R01_DEC25_A","R01_DEC25_A","R01_DEC25_A","20251213",51,-11,33.75,-8.25,12,33,52,-13,-7,73,229),
        new Scenario("R01_DEC25_B","R01_DEC25_B","R01_DEC25_B","20251221",51,-11,33.75,-8.25,12,33,52,-13,-7,73,229),
        new Scenario("R01_DEC25_C","R01_DEC25_C","R01_DEC25_C","20251229",51,-11,33.75,-8.25,12,33,52,-13,-7,73,229),
        new Scenario("R01_MAR26_A","R01_MAR26_A","R01_MAR26_A","20260301",51,-11,33.75,-8.25,12,33,52,-13,-7,73,229),
        new Scenario("R01_MAR26_B","R01_MAR26_B","R01_MAR26_B","20260318",51,-11,33.75,-8.25,12,33,52,-13,-7,73,229),
        new Scenario("R01_MAR26_C","R01_MAR26_C","R01_MAR26_C","20260325",51,-11,33.75,-8.25,12,33,52,-13,-7,73,229),
        new Scenario("R02_JUL25_A","R02_JUL25_A","R02_JUL25_A","20250713",-4.75,55.75,-19.75,57.5,6,-21,-4,53,59,73,205),
        new Scenario("R02_JUL25_B","R02_JUL25_B","R02_JUL25_B","20250721",-4.75,55.75,-19.75,57.5,6,-21,-4,53,59,73,205),
        new Scenario("R02_JUL25_C","R02_JUL25_C","R02_JUL25_C","20250729",-4.75,55.75,-19.75,57.5,6,-21,-4,53,59,73,205),
        new Scenario("R02_SEP25_A","R02_SEP25_A","R02_SEP25_A","20250913",-4.75,55.75,-19.75,57.5,6,-21,-4,53,59,73,205),
        new Scenario("R02_SEP25_B","R02_SEP25_B","R02_SEP25_B","20250921",-4.75,55.75,-19.75,57.5,6,-21,-4,53,59,73,205),
        new Scenario("R02_SEP25_C","R02_SEP25_C","R02_SEP25_C","20250929",-4.75,55.75,-19.75,57.5,6,-21,-4,53,59,73,205),
        new Scenario("R02_DEC25_A","R02_DEC25_A","R02_DEC25_A","20251213",-4.75,55.75,-19.75,57.5,6,-21,-4,53,59,73,205),
        new Scenario("R02_DEC25_B","R02_DEC25_B","R02_DEC25_B","20251221",-4.75,55.75,-19.75,57.5,6,-21,-4,53,59,73,205),
        new Scenario("R02_DEC25_C","R02_DEC25_C","R02_DEC25_C","20251229",-4.75,55.75,-19.75,57.5,6,-21,-4,53,59,73,205),
        new Scenario("R02_MAR26_A","R02_MAR26_A","R02_MAR26_A","20260301",-4.75,55.75,-19.75,57.5,6,-21,-4,53,59,73,205),
        new Scenario("R02_MAR26_B","R02_MAR26_B","R02_MAR26_B","20260318",-4.75,55.75,-19.75,57.5,6,-21,-4,53,59,73,205),
        new Scenario("R02_MAR26_C","R02_MAR26_C","R02_MAR26_C","20260325",-4.75,55.75,-19.75,57.5,6,-21,-4,53,59,73,205),
        new Scenario("R03_JUL25_A","R03_JUL25_A","R03_JUL25_A","20250713",15.25,123.0,31.75,132,6,14,33,121,133,145,229),
        new Scenario("R03_JUL25_B","R03_JUL25_B","R03_JUL25_B","20250721",15.25,123.0,31.75,132,6,14,33,121,133,145,229),
        new Scenario("R03_JUL25_C","R03_JUL25_C","R03_JUL25_C","20250729",15.25,123.0,31.75,132,6,14,33,121,133,145,229),
        new Scenario("R03_SEP25_A","R03_SEP25_A","R03_SEP25_A","20250913",15.25,123.0,31.75,132,6,14,33,121,133,145,229),
        new Scenario("R03_SEP25_B","R03_SEP25_B","R03_SEP25_B","20250921",15.25,123.0,31.75,132,6,14,33,121,133,145,229),
        new Scenario("R03_SEP25_C","R03_SEP25_C","R03_SEP25_C","20250929",15.25,123.0,31.75,132,6,14,33,121,133,145,229),
        new Scenario("R03_DEC25_A","R03_DEC25_A","R03_DEC25_A","20251213",15.25,123.0,31.75,132,6,14,33,121,133,145,229),
        new Scenario("R03_DEC25_B","R03_DEC25_B","R03_DEC25_B","20251221",15.25,123.0,31.75,132,6,14,33,121,133,145,229),
        new Scenario("R03_DEC25_C","R03_DEC25_C","R03_DEC25_C","20251229",15.25,123.0,31.75,132,6,14,33,121,133,145,229),
        new Scenario("R03_MAR26_A","R03_MAR26_A","R03_MAR26_A","20260301",15.25,123.0,31.75,132,6,14,33,121,133,145,229),
        new Scenario("R03_MAR26_B","R03_MAR26_B","R03_MAR26_B","20260318",15.25,123.0,31.75,132,6,14,33,121,133,145,229),
        new Scenario("R03_MAR26_C","R03_MAR26_C","R03_MAR26_C","20260325",15.25,123.0,31.75,132,6,14,33,121,133,145,229),
        new Scenario("R04_JUL25_A","R04_JUL25_A","R04_JUL25_A","20250713",47.75,-125.5,32,-118.75,12,31,49,-128,-116,145,217),
        new Scenario("R04_JUL25_B","R04_JUL25_B","R04_JUL25_B","20250721",47.75,-125.5,32,-118.75,12,31,49,-128,-116,145,217),
        new Scenario("R04_JUL25_C","R04_JUL25_C","R04_JUL25_C","20250729",47.75,-125.5,32,-118.75,12,31,49,-128,-116,145,217),
        new Scenario("R04_SEP25_A","R04_SEP25_A","R04_SEP25_A","20250913",47.75,-125.5,32,-118.75,12,31,49,-128,-116,145,217),
        new Scenario("R04_SEP25_B","R04_SEP25_B","R04_SEP25_B","20250921",47.75,-125.5,32,-118.75,12,31,49,-128,-116,145,217),
        new Scenario("R04_SEP25_C","R04_SEP25_C","R04_SEP25_C","20250929",47.75,-125.5,32,-118.75,12,31,49,-128,-116,145,217),
        new Scenario("R04_DEC25_A","R04_DEC25_A","R04_DEC25_A","20251213",47.75,-125.5,32,-118.75,12,31,49,-128,-116,145,217),
        new Scenario("R04_DEC25_B","R04_DEC25_B","R04_DEC25_B","20251221",47.75,-125.5,32,-118.75,12,31,49,-128,-116,145,217),
        new Scenario("R04_DEC25_C","R04_DEC25_C","R04_DEC25_C","20251229",47.75,-125.5,32,-118.75,12,31,49,-128,-116,145,217),
        new Scenario("R04_MAR26_A","R04_MAR26_A","R04_MAR26_A","20260301",47.75,-125.5,32,-118.75,12,31,49,-128,-116,145,217),
        new Scenario("R04_MAR26_B","R04_MAR26_B","R04_MAR26_B","20260318",47.75,-125.5,32,-118.75,12,31,49,-128,-116,145,217),
        new Scenario("R04_MAR26_C","R04_MAR26_C","R04_MAR26_C","20260325",47.75,-125.5,32,-118.75,12,31,49,-128,-116,145,217),
        new Scenario("R05_JUL25_A","R05_JUL25_A","R05_JUL25_A","20250713",25.25,-79.75,40,-69.5,12,24,41,-81,-68,157,205),
        new Scenario("R05_JUL25_B","R05_JUL25_B","R05_JUL25_B","20250721",25.25,-79.75,40,-69.5,12,24,41,-81,-68,157,205),
        new Scenario("R05_JUL25_C","R05_JUL25_C","R05_JUL25_C","20250729",25.25,-79.75,40,-69.5,12,24,41,-81,-68,157,205),
        new Scenario("R05_SEP25_A","R05_SEP25_A","R05_SEP25_A","20250913",25.25,-79.75,40,-69.5,12,24,41,-81,-68,157,205),
        new Scenario("R05_SEP25_B","R05_SEP25_B","R05_SEP25_B","20250921",25.25,-79.75,40,-69.5,12,24,41,-81,-68,157,205),
        new Scenario("R05_SEP25_C","R05_SEP25_C","R05_SEP25_C","20250929",25.25,-79.75,40,-69.5,12,24,41,-81,-68,157,205),
        new Scenario("R05_DEC25_A","R05_DEC25_A","R05_DEC25_A","20251213",25.25,-79.75,40,-69.5,12,24,41,-81,-68,157,205),
        new Scenario("R05_DEC25_B","R05_DEC25_B","R05_DEC25_B","20251221",25.25,-79.75,40,-69.5,12,24,41,-81,-68,157,205),
        new Scenario("R05_DEC25_C","R05_DEC25_C","R05_DEC25_C","20251229",25.25,-79.75,40,-69.5,12,24,41,-81,-68,157,205),
        new Scenario("R05_MAR26_A","R05_MAR26_A","R05_MAR26_A","20260301",25.25,-79.75,40,-69.5,12,24,41,-81,-68,157,205),
        new Scenario("R05_MAR26_B","R05_MAR26_B","R05_MAR26_B","20260318",25.25,-79.75,40,-69.5,12,24,41,-81,-68,157,205),
        new Scenario("R05_MAR26_C","R05_MAR26_C","R05_MAR26_C","20260325",25.25,-79.75,40,-69.5,12,24,41,-81,-68,157,205),
        new Scenario("R06_JUL25_A","R06_JUL25_A","R06_JUL25_A","20250713",-18.25,151.5,-35,152.75,6,-36,-17,150,156,73,229),
        new Scenario("R06_JUL25_B","R06_JUL25_B","R06_JUL25_B","20250721",-18.25,151.5,-35,152.75,6,-36,-17,150,156,73,229),
        new Scenario("R06_JUL25_C","R06_JUL25_C","R06_JUL25_C","20250729",-18.25,151.5,-35,152.75,6,-36,-17,150,156,73,229),
        new Scenario("R06_SEP25_A","R06_SEP25_A","R06_SEP25_A","20250913",-18.25,151.5,-35,152.75,6,-36,-17,150,156,73,229),
        new Scenario("R06_SEP25_B","R06_SEP25_B","R06_SEP25_B","20250921",-18.25,151.5,-35,152.75,6,-36,-17,150,156,73,229),
        new Scenario("R06_SEP25_C","R06_SEP25_C","R06_SEP25_C","20250929",-18.25,151.5,-35,152.75,6,-36,-17,150,156,73,229),
        new Scenario("R06_DEC25_A","R06_DEC25_A","R06_DEC25_A","20251213",-18.25,151.5,-35,152.75,6,-36,-17,150,156,73,229),
        new Scenario("R06_DEC25_B","R06_DEC25_B","R06_DEC25_B","20251221",-18.25,151.5,-35,152.75,6,-36,-17,150,156,73,229),
        new Scenario("R06_DEC25_C","R06_DEC25_C","R06_DEC25_C","20251229",-18.25,151.5,-35,152.75,6,-36,-17,150,156,73,229),
        new Scenario("R06_MAR26_A","R06_MAR26_A","R06_MAR26_A","20260301",-18.25,151.5,-35,152.75,6,-36,-17,150,156,73,229),
        new Scenario("R06_MAR26_B","R06_MAR26_B","R06_MAR26_B","20260318",-18.25,151.5,-35,152.75,6,-36,-17,150,156,73,229),
        new Scenario("R06_MAR26_C","R06_MAR26_C","R06_MAR26_C","20260325",-18.25,151.5,-35,152.75,6,-36,-17,150,156,73,229),
    };

    static final ObjectiveWeights COMPOSITE_W = new ObjectiveWeights(0.5, 0.3, 0.2);
    static NavigationConfig buildConfig(Scenario sc) {
        NavigationConfig cfg = new NavigationConfig();
        String inputRoot = System.getProperty("nav.inputRoot");
        boolean useUnifiedMissingPolicy = inputRoot != null && !inputRoot.isBlank();
        if (useUnifiedMissingPolicy
                && !"ocean_idw_v1".equals(System.getProperty("nav.missingPolicy"))) {
            throw new IllegalStateException(
                    "nav.inputRoot requires -Dnav.missingPolicy=ocean_idw_v1");
        }
        cfg.dataFolder = useUnifiedMissingPolicy
                ? Paths.get(inputRoot, sc.dataFolder).normalize().toString()
                : sc.dataFolder;
        cfg.navigationDate = sc.navDate;
        cfg.departureHour = sc.depHour;
        cfg.area = new NavigationArea(sc.latMin, sc.latMax, sc.lonMin, sc.lonMax);
        cfg.grid = new NavigationGrid(sc.nx, sc.ny, sc.startX, sc.startY, sc.endX, sc.endY);
        cfg.shipParameters = makeShip();
        cfg.obstacleFileName = "obstacle_map.json";
        return cfg;
    }

    static ShipParameters makeShip() {
        ShipParameters sp = new ShipParameters();
        if (Boolean.getBoolean("nav.r1.component")) {
            sp.shipDraft=6.15;sp.shipSpeed=9.256149419710122/0.5144;
            sp.shipLength=142.;sp.shipWidth=19.06;sp.shipDisplacement=8431.8;
            return sp;
        }
        sp.shipDraft = 4.0; sp.shipSpeed = 6.0; sp.shipLength = 60.0;
        sp.shipWidth = 13.0; sp.shipDisplacement = 1500.0;
        return sp;
    }

}
