// Simcenter STAR-CCM+ macro: BuildCase_TEMPLATE.java
// Target: Simcenter STAR-CCM+ 18.02 (same major version as the Setonix module
// starccm/18.02.008-R8 and the local install 18.02.010-R8).
//
// STATUS: TEMPLATE. Compile-checked with javac against the local 18.02 jars only.
// It has NEVER been executed inside STAR-CCM+. Run it first on a workstation
// (GUI, File > Macro > Play) with a throw-away .sim and compare every step with
// a recorded macro before trusting it in batch.
//
// What it does (set-up only):
//   units, wind-aligned domain block, STL import, boolean subtraction,
//   physics continuum (steady, constant density, segregated, k-epsilon),
//   ABL inlet field functions, nested volumetric mesh controls, saves the .sim.
// What it deliberately does NOT do:
//   it never generates the volume mesh, never runs the solver, never submits.
//   Region / boundary assignment is left as a checked TODO (surface names come
//   from the block split, which must be confirmed interactively once).
//
// Inputs: environment variable WIND_CASE_PROPS = path to cases/<id>/case.properties
//         environment variable WIND_ALLOW_BUILD = 1 (anything else -> abort)
package macro;

import java.io.File;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

import star.base.neo.DoubleVector;
import star.base.neo.NeoObjectVector;
import star.base.neo.StringVector;
import star.common.*;
import star.flow.ConstantDensityModel;
import star.keturb.KEpsilonTurbulence;
import star.keturb.SkeTwoLayerTurbModel;
import star.keturb.RkeTwoLayerTurbModel;
import star.keturb.KeTwoLayerAllYplusWallTreatment;
import star.material.ConstantMaterialPropertyMethod;
import star.material.Gas;
import star.material.SingleComponentGasModel;
import star.flow.ConstantDensityProperty;
import star.flow.DynamicViscosityProperty;
import star.meshing.*;
import star.metrics.ThreeDimensionalModel;
import star.segregatedflow.SegregatedFlowModel;
import star.turbulence.RansTurbulenceModel;
import star.turbulence.TurbulentModel;

public class BuildCase_TEMPLATE extends StarMacro {

  private Properties p;
  private File caseDir;

  public void execute() {
    if (!"1".equals(System.getenv("WIND_ALLOW_BUILD"))) {
      throw new RuntimeException("WIND_ALLOW_BUILD != 1 : template refuses to run (PREPARE_ONLY round).");
    }
    String propsPath = System.getenv("WIND_CASE_PROPS");
    if (propsPath == null) {
      throw new RuntimeException("Set WIND_CASE_PROPS to cases/<case_id>/case.properties");
    }
    p = new Properties();
    try (InputStreamReader r = new InputStreamReader(new FileInputStream(propsPath), StandardCharsets.UTF_8)) {
      p.load(r);
    } catch (Exception e) {
      throw new RuntimeException("cannot read " + propsPath, e);
    }
    caseDir = new File(propsPath).getAbsoluteFile().getParentFile();
    File projectRoot = caseDir.getParentFile().getParentFile();

    Simulation sim = getActiveSimulation();
    Units m = (Units) sim.getUnitsManager().getObject("m");
    sim.println("[wind] building " + p.getProperty("case_id") + " (TEMPLATE)");

    // 1) wind-aligned coordinate system: basis0 = flow direction, origin at inlet corner
    double hd = Math.toRadians(d("flow_heading_deg"));
    LabCoordinateSystem lab = sim.getCoordinateSystemManager().getLabCoordinateSystem();
    CartesianCoordinateSystem wind = lab.getLocalCoordinateSystemManager()
        .createLocalCoordinateSystem(CartesianCoordinateSystem.class, "Cartesian");
    wind.setPresentationName("WindAligned");
    wind.getOrigin().setCoordinate(m, m, m, new DoubleVector(new double[] {d("corner0_x"), d("corner0_y"), 0.0}));
    wind.setBasis0(new DoubleVector(new double[] {Math.cos(hd), Math.sin(hd), 0.0}));
    wind.setBasis1(new DoubleVector(new double[] {-Math.sin(hd), Math.cos(hd), 0.0}));

    // 2) domain block in the wind-aligned system (x: inlet -> outlet, y: across, z: up)
    MeshPartFactory mpf = sim.get(MeshPartFactory.class);
    SimpleBlockPart domain = mpf.createNewBlockPart(sim.get(SimulationPartManager.class));
    domain.setPresentationName("Domain");
    domain.setCoordinateSystem(wind);
    domain.getCorner1().setCoordinateSystem(wind);
    domain.getCorner1().setCoordinate(m, m, m, new DoubleVector(new double[] {0.0, 0.0, 0.0}));
    domain.getCorner2().setCoordinateSystem(wind);
    domain.getCorner2().setCoordinate(m, m, m, new DoubleVector(new double[] {d("domain_L"), d("domain_W"), d("domain_H")}));

    // 3) buildings (one STL 'solid' per object ID) and subtraction
    String stl = p.getProperty("geometry_stl", "").trim();
    GeometryPart fluid = domain;
    if (!stl.isEmpty()) {
      PartImportManager pim = sim.get(PartImportManager.class);
      pim.importStlPart(new File(projectRoot, stl).getAbsolutePath(), "OneSurfacePerPatch", m, true, 1.0E-5);
      MeshPart bld = (MeshPart) sim.get(SimulationPartManager.class).getPart(new File(stl).getName().replace(".stl", ""));
      MeshActionManager mam = sim.get(MeshActionManager.class);
      fluid = mam.subtractParts(new NeoObjectVector(new Object[] {domain, bld}), domain, "Discrete");
      fluid.setPresentationName("Fluid");
    }

    // 4) refinement blocks (lab = local frame of the study, axis-aligned)
    String[] zones = {"Z3_local", "Z2_focus", "Z1_block"};
    SimpleBlockPart[] zoneParts = new SimpleBlockPart[zones.length];
    for (int i = 0; i < zones.length; i++) {
      String[] b = p.getProperty(zones[i] + "_box").split(",");
      SimpleBlockPart z = mpf.createNewBlockPart(sim.get(SimulationPartManager.class));
      z.setPresentationName(zones[i]);
      z.getCorner1().setCoordinate(m, m, m, new DoubleVector(new double[] {f(b[0]), f(b[2]), f(b[4])}));
      z.getCorner2().setCoordinate(m, m, m, new DoubleVector(new double[] {f(b[1]), f(b[3]), f(b[5])}));
      zoneParts[i] = z;
    }

    // 5) physics: steady, constant-density air, segregated, RANS k-epsilon
    PhysicsContinuum pc = sim.getContinuumManager().createContinuum(PhysicsContinuum.class);
    pc.setPresentationName("Air_RANS");
    pc.enable(ThreeDimensionalModel.class);
    pc.enable(SteadyModel.class);
    pc.enable(SingleComponentGasModel.class);
    pc.enable(SegregatedFlowModel.class);
    pc.enable(ConstantDensityModel.class);
    pc.enable(TurbulentModel.class);
    pc.enable(RansTurbulenceModel.class);
    pc.enable(KEpsilonTurbulence.class);
    if ("RKE".equals(p.getProperty("turbulence"))) {
      pc.enable(RkeTwoLayerTurbModel.class);
    } else {
      pc.enable(SkeTwoLayerTurbModel.class);   // TODO confirm: pure high-y+ standard k-eps variant for ABL consistency
    }
    pc.enable(KeTwoLayerAllYplusWallTreatment.class);   // TODO confirm rough-wall function form vs z0 (roughness.json)
    Gas air = (Gas) pc.getModelManager().getModel(SingleComponentGasModel.class).getMaterial();
    ((ConstantMaterialPropertyMethod) air.getMaterialProperties().getMaterialProperty(ConstantDensityProperty.class).getMethod())
        .getQuantity().setValue(d("rho"));
    ((ConstantMaterialPropertyMethod) air.getMaterialProperties().getMaterialProperty(DynamicViscosityProperty.class).getMethod())
        .getQuantity().setValue(d("mu"));

    // 6) ABL inlet profile as field functions (same formulas as scripts/windlib/abl.py)
    double kappa = 0.41, cmu = 0.09, zref = 10.0, z0 = d("z0"), u10 = d("U10");
    double ustar = kappa * u10 / Math.log((zref + z0) / z0);
    String z = "$$Position(@CoordinateSystem(\"Laboratory\"))[2]";
    ff(sim, "Uabl", String.format(java.util.Locale.ROOT, "%.8g/%.4g*log((max(%s,0)+%.6g)/%.6g)", ustar, kappa, z, z0, z0), false);
    ff(sim, "Uvec_abl", String.format(java.util.Locale.ROOT, "[$Uabl*%.8f, $Uabl*%.8f, 0]", Math.cos(hd), Math.sin(hd)), true);
    ff(sim, "k_abl", String.format(java.util.Locale.ROOT, "%.8g", ustar * ustar / Math.sqrt(cmu)), false);
    ff(sim, "eps_abl", String.format(java.util.Locale.ROOT, "%.8g/(%.4g*(max(%s,0)+%.6g))", Math.pow(ustar, 3), kappa, z, z0), false);

    // 7) automated mesh operation + nested volumetric controls (NOT executed here)
    AutoMeshOperation amo = sim.get(MeshOperationManager.class).createAutoMeshOperation(
        new StringVector(new String[] {"star.resurfacer.ResurfacerAutoMesher", "star.trimmer.TrimmerAutoMesher", "star.prismmesher.PrismAutoMesher"}),
        new NeoObjectVector(new Object[] {fluid}));
    amo.setPresentationName("Mesh_" + p.getProperty("case_id"));
    amo.getDefaultValues().get(BaseSize.class).setValueAndUnits(d("base_size"), m);
    for (int i = 0; i < zones.length; i++) {
      VolumeCustomMeshControl vc = amo.getCustomMeshControls().createVolumeControl();
      vc.setPresentationName("VC_" + zones[i]);
      vc.getGeometryObjects().setObjects(zoneParts[i]);
      // TODO in GUI once: enable 'Trimmer > Customize isotropic size' and set absolute size
      sim.println("[wind] volumetric control " + zones[i] + " target dx = " + p.getProperty(zones[i] + "_dx") + " m (set in GUI, see TODO)");
    }

    // 8) TODO (record once in GUI, then paste here): split Domain surface by angle into
    //    Inlet / Outlet / Sides / Top / Ground, create region from Fluid, assign
    //    VelocityInlet (Uvec_abl, k_abl, eps_abl), PressureOutlet, Symmetry sides,
    //    top condition per flow.json, rough ground wall (z0 -> backend roughness).
    //    Import probes_xyz as a table point set. Add mass-flow and patch monitors.

    String out = new File(caseDir, p.getProperty("case_id") + "_setup.sim").getAbsolutePath();
    if (new File(out).exists()) {
      throw new RuntimeException("refusing to overwrite existing " + out);
    }
    sim.saveState(out);
    sim.println("[wind] saved set-up (no mesh, no solution): " + out);
  }

  private double d(String key) {
    String v = p.getProperty(key);
    if (v == null) throw new RuntimeException("missing property " + key);
    return Double.parseDouble(v.trim());
  }

  private static double f(String s) {
    return Double.parseDouble(s.trim());
  }

  private static void ff(Simulation sim, String name, String def, boolean vector) {
    UserFieldFunction u = sim.getFieldFunctionManager().createFieldFunction();
    u.setPresentationName(name);
    u.setFunctionName(name);
    if (vector) {
      u.getTypeOption().setSelected(FieldFunctionTypeOption.Type.VECTOR);
    }
    u.setDefinition(def);
  }
}
