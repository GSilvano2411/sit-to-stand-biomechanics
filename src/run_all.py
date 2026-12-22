"""Run the whole analysis, from the MediaPipe points to the figures (about one minute)."""
import step1_cutoff
import step2_filter
import step3_angles
import step4_polynomials
import step5_center_of_mass
import step6_hand_force
import step7_inverse_dynamics
from common import TABLES, pd


def main():
    step1_cutoff.main()
    step2_filter.main()
    angles = step3_angles.main()
    step4_polynomials.main()
    com = step5_center_of_mass.main()
    hands = step6_hand_force.main()
    moments, moments_no_hands = step7_inverse_dynamics.main()
    pd.concat({"angles [deg]": angles, "center of mass": com, "hand force": hands,
               "moments, hands 18% BW": moments, "moments, hands 0% BW": moments_no_hands},
              names=["group", "variable"]).round(4).to_csv(TABLES / "summary_A_vs_B.csv")
    import step8_figures
    step8_figures.main()


if __name__ == "__main__":
    main()
