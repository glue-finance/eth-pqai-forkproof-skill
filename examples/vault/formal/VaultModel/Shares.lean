/-!
# The vault's share arithmetic, over all numbers

The definitions are written by hand from `src/Vault.sol` and `src/Math512.sol`, line for line, with natural numbers in the
place of 256-bit words. `formal/README.md` says what ties them to the contract and what they leave out.
-/

namespace VaultModel

/-- `Math512.mulDiv`: the product divided, rounded down. -/
def mulDiv (a b d : Nat) : Nat := a * b / d

/-- `Math512.mulDivUp`: the product divided, rounded up. -/
def mulDivUp (a b d : Nat) : Nat := if a * b % d = 0 then a * b / d else a * b / d + 1

/-- What the vault's share arithmetic reads. `elapsed` is the time since the last harvest, in seconds. -/
structure Books where
  totalShares : Nat
  totalAssets : Nat
  lockedYield : Nat
  elapsed : Nat

/-- `Vault.HARVEST_EVERY`. -/
def release : Nat := 3600

/-- `Vault.DEAD_SHARES`. -/
def deadShares : Nat := 1000

/-- `Vault._locked`: the yield of the last harvest that is not released yet. -/
def locked (v : Books) (up : Bool) : Nat :=
  if v.elapsed ≥ release then 0
  else if up then mulDivUp v.lockedYield (release - v.elapsed) release
  else mulDiv v.lockedYield (release - v.elapsed) release

/-- `Vault.previewDeposit`: the shares a deposit mints. -/
def previewDeposit (v : Books) (assets : Nat) : Nat :=
  if v.totalShares = 0 then (if assets > deadShares then assets - deadShares else 0)
  else mulDiv assets v.totalShares (v.totalAssets - locked v false)

/-- `Vault.previewWithdraw`, with `Vault.liveAssets` in it: the asset a withdrawal pays. -/
def previewWithdraw (v : Books) (shares : Nat) : Nat :=
  if v.totalShares = 0 then 0 else mulDiv shares (v.totalAssets - locked v true) v.totalShares

/-- The books after `Vault.deposit` of `assets`, all of which arrived. -/
def afterDeposit (v : Books) (assets : Nat) : Books :=
  { v with
    totalShares := (if v.totalShares = 0 then deadShares else v.totalShares) + previewDeposit v assets
    totalAssets := v.totalAssets + assets }

/-- The ceiling is the floor, or one more. -/
theorem floor_le_ceil (a b d : Nat) : mulDiv a b d ≤ mulDivUp a b d := by
  unfold mulDiv mulDivUp
  split <;> omega

/-- The yield still locked, rounded up, is at least the same yield rounded down. -/
theorem locked_down_le_up (v : Books) : locked v false ≤ locked v true := by
  unfold locked
  split
  · exact Nat.le_refl 0
  · simpa using floor_le_ceil _ _ _

/-- Whoever deposits and withdraws at once is never paid more than it put in, whatever the books and the amount. The one
case left out is a vault that has yield and no shares yet: its first depositor receives that yield. -/
theorem round_trip_never_pays_more (v : Books) (assets : Nat) (kept : locked v true ≤ v.totalAssets)
    (first : v.totalShares = 0 → v.totalAssets = 0) :
    previewWithdraw (afterDeposit v assets) (previewDeposit v assets) ≤ assets := by
  have down := locked_down_le_up v
  unfold previewWithdraw
  split
  · exact Nat.zero_le _
  · show previewDeposit v assets * (v.totalAssets + assets - locked v true) / (afterDeposit v assets).totalShares ≤ assets
    apply Nat.div_le_of_le_mul
    show _ ≤ ((if v.totalShares = 0 then deadShares else v.totalShares) + previewDeposit v assets) * assets
    rw [Nat.add_mul]
    by_cases none : v.totalShares = 0
    · have empty := first none
      have within : previewDeposit v assets * (v.totalAssets + assets - locked v true) ≤ previewDeposit v assets * assets :=
        Nat.mul_le_mul_left _ (by omega)
      omega
    · have floor : previewDeposit v assets * (v.totalAssets - locked v false) ≤ assets * v.totalShares := by
        unfold previewDeposit mulDiv
        simp only [none, ↓reduceIte]
        exact Nat.div_mul_le_self _ _
      have within : previewDeposit v assets * (v.totalAssets + assets - locked v true)
          ≤ previewDeposit v assets * ((v.totalAssets - locked v false) + assets) :=
        Nat.mul_le_mul_left _ (by omega)
      simp only [none, ↓reduceIte]
      rw [Nat.mul_comm v.totalShares assets]
      rw [Nat.mul_add] at within
      omega

/-- A deposit never lowers what the shares of anybody else can take in the same second. -/
theorem deposit_never_dilutes (v : Books) (assets others : Nat) (some : 0 < v.totalShares)
    (kept : locked v true ≤ v.totalAssets) :
    previewWithdraw v others ≤ previewWithdraw (afterDeposit v assets) others := by
  have down := locked_down_le_up v
  have none : ¬v.totalShares = 0 := by omega
  have after : (afterDeposit v assets).totalShares = v.totalShares + previewDeposit v assets := by
    simp [afterDeposit, none]
  have floor : previewDeposit v assets * (v.totalAssets - locked v true) ≤ assets * v.totalShares := by
    refine Nat.le_trans (Nat.mul_le_mul_left _ (show _ ≤ v.totalAssets - locked v false by omega)) ?_
    unfold previewDeposit mulDiv
    simp only [none, ↓reduceIte]
    exact Nat.div_mul_le_self _ _
  have full : ¬(afterDeposit v assets).totalShares = 0 := by omega
  unfold previewWithdraw
  simp only [none, full, ↓reduceIte]
  rw [after]
  show others * (v.totalAssets - locked v true) / v.totalShares
    ≤ others * (v.totalAssets + assets - locked v true) / (v.totalShares + previewDeposit v assets)
  rw [Nat.le_div_iff_mul_le (by omega)]
  apply Nat.le_of_mul_le_mul_right _ some
  generalize live : v.totalAssets - locked v true = l at *
  have more : v.totalAssets + assets - locked v true = l + assets := by omega
  rw [more]
  generalize previewDeposit v assets = s at *
  generalize v.totalShares = t at *
  calc others * l / t * (t + s) * t = others * l / t * t * (t + s) := by rw [Nat.mul_right_comm]
    _ ≤ others * l * (t + s) := Nat.mul_le_mul_right _ (Nat.div_mul_le_self _ _)
    _ = others * (l * t + s * l) := by rw [Nat.mul_assoc, Nat.mul_add, Nat.mul_comm l s]
    _ ≤ others * (l * t + assets * t) := Nat.mul_le_mul_left _ (Nat.add_le_add_left floor _)
    _ = others * (l + assets) * t := by rw [← Nat.add_mul, Nat.mul_assoc]

/-- The payouts of a list of holders, times all the shares, never pass their shares times what the shares are worth. -/
theorem payouts_times_shares (l t : Nat) (holders : List Nat) :
    (holders.map (fun shares => mulDiv shares l t)).sum * t ≤ holders.sum * l := by
  induction holders with
  | nil => simp
  | cons h rest step =>
    simp only [List.map_cons, List.sum_cons, Nat.add_mul]
    exact Nat.add_le_add (Nat.div_mul_le_self _ _) step

/-- What every holder can take, added up, never passes what the shares are worth, for any number of holders. -/
theorem everyone_can_be_paid (v : Books) (holders : List Nat) (all : holders.sum ≤ v.totalShares) :
    (holders.map (previewWithdraw v)).sum ≤ v.totalAssets - locked v true := by
  by_cases none : v.totalShares = 0
  · have zero : ∀ l : List Nat, (l.map (previewWithdraw v)).sum = 0 := by
      intro l
      induction l with
      | nil => rfl
      | cons h rest step => simp [previewWithdraw, none] at step ⊢; exact step
    rw [zero]
    exact Nat.zero_le _
  · have same : previewWithdraw v = fun shares => mulDiv shares (v.totalAssets - locked v true) v.totalShares := by
      funext x; simp [previewWithdraw, none]
    rw [same]
    apply Nat.le_of_mul_le_mul_right _ (Nat.pos_of_ne_zero none)
    refine Nat.le_trans (payouts_times_shares _ _ _) ?_
    rw [Nat.mul_comm (v.totalAssets - locked v true)]
    exact Nat.mul_le_mul_right _ all

end VaultModel
