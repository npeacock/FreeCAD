# SPDX-License-Identifier: LGPL-2.1-or-later

from typing import Any, Final

from Base.Metadata import constmethod, export

from App.Part import Part
from App.DocumentObject import DocumentObject

@export(Include="Mod/Assembly/App/AssemblyObject.h", Namespace="Assembly")
class AssemblyObject(Part):
    """
    This class handles document objects in Assembly

    Author: Ondsel (development@ondsel.com)
    License: LGPL-2.1-or-later
    """

    @constmethod
    def solve(self, enableUndo: bool = False, /) -> int:
        """
        Solve the assembly and update part placements.

        Args:
        enableRedo: Whether the solve save the initial position of parts
        to enable undoing it even without a transaction.
        Defaults to `False` ie the solve cannot be undone if called
        outside of a transaction.

        Returns:
        0 in case of success, otherwise the following codes in this order of
        priority:
        -6 if no parts are fixed.
        -4 if over-constrained,
        -3 if conflicting constraints,
        -5 if malformed constraints, including a joint with a broken or
        missing reference, a coupling joint (Gears, Belt, RackPinion,
        Screw) with no connecting joint to ground, a jointed island of
        parts with no path to ground, or a part that is neither grounded
        nor jointed at all (a free-floating part),
        -1 if solver error,
        -2 if redundant constraints.
        """

    @constmethod
    def getLastDoF(self) -> int:
        """Degrees of freedom reported by the last solve().

        getLastDoF() -> int

        NOTE: this is the 6 * number-of-components upper bound set by updateSolveStatus(), not the residual DoF after constraining. The
        solver does not report a residual DoF back to this layer, so a
        Revolute bracket+pin assembly reports 12 here while its true
        residual DoF is 1."""
        ...

    @constmethod
    def getLastSolverStatus(self) -> int:
        """Return code of the last solve() (0 ok, -5 malformed, -6 no parts
        fixed, -1 solver error).

        getLastSolverStatus() -> int

        Set by solve() itself at every exit; 0 before the first solve and
        after a successful solve."""
        ...

    @constmethod
    def getLastHasConflicts(self) -> bool:
        """True if the last solve reported conflicting constraints.

        getLastHasConflicts() -> bool

        NOTE: the solver never reports conflicts back to this layer, so
        this is False today. It is exposed so scripts and the GUI can read
        the field instead of assuming it."""
        ...

    @constmethod
    def getLastHasRedundancies(self) -> bool:
        """True if the last solve reported redundant constraints.

        getLastHasRedundancies() -> bool

        NOTE: set by updateSolveStatus() when the last solve left redundant joints; see getLastRedundant()."""
        ...

    @constmethod
    def getLastHasPartialRedundancies(self) -> bool:
        """True if the last solve reported partially redundant constraints.

        getLastHasPartialRedundancies() -> bool

        NOTE: same solver-reporting limitation as getLastHasConflicts()."""
        ...

    @constmethod
    def getLastHasMalformedConstraints(self) -> bool:
        """True if the last solve returned -5 (malformed).

        getLastHasMalformedConstraints() -> bool

        Set by solve() itself on every -5 exit (broken joint reference,
        dropped coupling / island joint, free-floating part); cleared at
        the start of each solve()."""
        ...

    @constmethod
    def getLastConflicting(self) -> list[str]:
        """Names of the joints reported as conflicting by the last solve.

        getLastConflicting() -> list[str]

        NOTE: empty today; updateSolveStatus() only reports redundant joints back so far."""
        ...

    @constmethod
    def getLastRedundant(self) -> list[str]:
        """Names of the joints reported as redundant by the last solve.

        getLastRedundant() -> list[str]

        NOTE: populated by updateSolveStatus() from the solver constraint report: names of joints with a constraint spec starting "Redundant"."""
        ...

    @constmethod
    def getLastPartiallyRedundant(self) -> list[str]:
        """Names of the joints reported as partially redundant by the last solve.

        getLastPartiallyRedundant() -> list[str]

        NOTE: empty today; updateSolveStatus() only reports redundant joints back so far."""
        ...

    @constmethod
    def getLastMalformedConstraints(self) -> list[int]:
        """Indices of the joints flagged malformed by the last solve.

        getLastMalformedConstraints() -> list[int]

        Each index is the joint's position in the assembly's own JointGroup
        (-1 for a joint that lives in a sub-assembly). Only set on -5 exits
        caused by a joint; a free-part -5 sets
        getLastHasMalformedConstraints() but adds no index, since no joint
        is malformed. Empty unless the last solve returned -5."""
        ...

    @constmethod
    def getLastLimitClamps(self) -> list[int]:
        """Indices of the joints clamped to their limits by the last solve.

        getLastLimitClamps() -> list[int]

        Each index is the joint's position in the assembly's own JointGroup
        (-1 for a joint that lives in a sub-assembly). Only set when the
        clamp pass moved a joint angle/distance back inside its enabled
        limits (piece 4); cleared at the start of each solve(). Empty
        unless the last solve clamped at least one joint. The clamp itself
        is also reported on the console as a warning naming the joint and
        the clamped value."""
        ...

    def checkInterference(self) -> list[tuple[str, str, float]]:
        """Run the interference check on demand and return the report.

        checkInterference() -> list[tuple[str, str, float]]

        Runs an OCCT boolean-common over the solved solids of the
        assembly's leaf components (links resolved, global placements
        applied) and returns the overlapping pairs as (part1 internal
        name, part2 internal name, overlap volume in mm^3). Report-only:
        never blocks the solve, never moves parts. The same report is
        kept in getLastInterferences() until the next solve() or
        checkInterference() call. A pair is reported only when the
        overlap volume exceeds 1e-7 mm^3 (touching faces share no
        volume). A boolean failure on one pair warns on the console and
        skips that pair, never the whole check."""
        ...

    @constmethod
    def getLastInterferences(self) -> list[tuple[str, str, float]]:
        """Overlapping part pairs found by the last interference check.

        getLastInterferences() -> list[tuple[str, str, float]]

        Each item is (part1 internal name, part2 internal name, overlap
        volume in mm^3). Set by checkInterference(), and by solve() only
        when the CheckInterference property is true (default false — the
        boolean check is expensive on large assemblies, so it does not
        run on every recompute). Cleared at the start of each solve();
        empty unless the last check found an overlap."""
        ...

    @constmethod
    def getLastCouplingMoves(self) -> list[int]:
        """Indices of the joints whose coupled part the last solve moved.

        getLastCouplingMoves() -> list[int]

        Each index is the joint's position in the assembly's own JointGroup
        (-1 for a joint that lives in a sub-assembly). Only set when the
        coupling pass moved a follower part to its ratio pose (piece 5);
        cleared at the start of each solve(). Empty unless the last solve
        moved at least one coupled part. The move itself is also reported
        on the console as a warning naming the joint, the moved part and
        the delta."""
        ...

    def preDrag(self, drag_parts: list["App.DocumentObject"]) -> None:
        """Start a drag: solve, then register the parts to drag.

        preDrag(drag_parts) -> None

        Args: drag_parts: parts to drag. Parts not connected to ground are
        ignored. After moving a dragged part's Placement, call doDragStep();
        call postDrag() when the drag ends."""
        ...

    def doDragStep(self) -> None:
        """One drag step: re-solve with the dragged parts at their current
        placements.

        doDragStep() -> None

        Only valid after preDrag()."""
        ...

    def postDrag(self) -> None:
        """End a drag started by preDrag().

        postDrag() -> None

        Only valid after preDrag()."""
        ...

    def getSubAssemblies(self) -> list["App.DocumentObject"]:
        """Sub-assemblies of this assembly (its AssemblyLink children).

        getSubAssemblies() -> list"""
        ...

    @constmethod
    def generateSimulation(self, simulationObject: DocumentObject, /) -> int:
        """
        Generate the simulation.

        Args:
        simulationObject: The simulation Object.

        Returns:
        0 in case of success, otherwise the following codes in this order of
        priority:
        -6 if no parts are fixed.
        -4 if over-constrained,
        -3 if conflicting constraints,
        -5 if malformed constraints
        -1 if solver error,
        -2 if redundant constraints.
        """

    @constmethod
    def updateForFrame(self, index: int, /) -> None:
        """
        Update entire assembly to frame number specified.

        Args:
            index: index of frame.

        Returns: None
        """

    @constmethod
    def numberOfFrames(self) -> int:
        """Return Number of frames"""

    @constmethod
    def updateSolveStatus(self) -> Any:
        """updateSolveStatus()

        Args: None

        Returns: None"""

    @constmethod
    def undoSolve(self) -> Any:
        """Undo the last solve of the assembly and return part placements to their initial position.

        undoSolve()

        Returns: None"""

    @constmethod
    def ensureIdentityPlacements(self) -> None:
        """
        Makes sure that LinkGroups or sub-assemblies have identity placements.
        """

    @constmethod
    def clearUndo(self) -> None:
        """
        Clear the registered undo positions.
        """

    @constmethod
    def isPartConnected(self, obj: DocumentObject, /) -> bool:
        """
        Check if a part is connected to the ground through joints.
        Returns: True if part is connected to ground.
        """

    @constmethod
    def isJointConnectingPartToGround(self, joint: DocumentObject, prop_name: str, /) -> Any:
        """
        Check if a joint is connecting a part to the ground.

        Args:
        - joint: document object of the joint to check.
        - prop_name: string 'Part1' or 'Part2' of the joint.

        Returns: True if part is connected to ground.
        """

    @constmethod
    def isPartGrounded(self, obj: DocumentObject, /) -> Any:
        """
        Check if a part has a grounded joint.

        Args:
        - obj: document object of the part to check.

        Returns: True if part has grounded joint.
        """

    @constmethod
    def exportAsASMT(self, file_name: str, /) -> None:
        """
        Export the assembly in a text format called ASMT.

        Args:
        - fileName: The name of the file where the ASMT will be exported.
        """

    @constmethod
    def getDownstreamParts(
        self, start_part: DocumentObject, joint_to_ignore: DocumentObject, /
    ) -> list[DocumentObject]:
        """
        Finds all parts connected to a start_part that are not connected to ground
        when a specific joint is ignored.

        This is used to find the entire rigid group of unconstrained components that
        should be moved together during a pre-solve operation or a drag.

        Args:
            start_part: The App.DocumentObject to begin the search from.
            joint_to_ignore: The App.DocumentObject (a joint) to temporarily
                             suppress during the connectivity check.

        Returns:
            A list of App.DocumentObject instances representing the downstream parts.
        """
    Joints: Final[list]
    """A list of all joints this assembly has."""
