// Simcenter STAR-CCM+ macro: LicenceProbe.java
// Minimal batch macro used to confirm that the UWA licence can be checked out.
// Creates nothing, saves nothing, runs nothing.
package macro;

import star.common.*;

public class LicenceProbe extends StarMacro {
  public void execute() {
    Simulation sim = getActiveSimulation();
    sim.println("[wind] licence probe OK - STAR-CCM+ session started");
  }
}
