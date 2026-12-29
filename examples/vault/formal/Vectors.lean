import VaultModel

/-!
Prints the model's own answers for the books and amounts below, as JSON. The output is kept in
`test/fixtures/vault-model.json`, and an ordinary test of the vault runs every row through the contract.
-/

open VaultModel

/-- One row: the books, the amount a depositor brings, and the shares a holder burns. -/
structure Case where
  books : Books
  assets : Nat
  shares : Nat

def word : Nat := 2 ^ 256 - 1

/-- Small figures, the edges of the release and of the rounding, and figures near the largest a word holds. -/
def cases : List Case := [
  ⟨⟨0, 0, 0, 3600⟩, 999, 1⟩,
  ⟨⟨0, 0, 0, 3600⟩, 1000, 1⟩,
  ⟨⟨0, 0, 0, 3600⟩, 1001, 1⟩,
  ⟨⟨0, 0, 0, 3600⟩, 5000000, 1⟩,
  ⟨⟨1000, 1000, 0, 0⟩, 7, 1000⟩,
  ⟨⟨3, 10, 0, 3600⟩, 10, 2⟩,
  ⟨⟨3, 10, 7, 0⟩, 10, 2⟩,
  ⟨⟨3, 10, 7, 1⟩, 10, 2⟩,
  ⟨⟨3, 10, 7, 1800⟩, 10, 2⟩,
  ⟨⟨3, 10, 7, 3599⟩, 10, 2⟩,
  ⟨⟨3, 10, 7, 3600⟩, 10, 2⟩,
  ⟨⟨5000000, 5250000, 225000, 1234⟩, 1000000, 4999000⟩,
  ⟨⟨5000000, 5250000, 225000, 3599⟩, 1, 1⟩,
  ⟨⟨999999999999999999, 1000000000000000001, 3, 1200⟩, 123456789012345678, 987654321⟩,
  ⟨⟨2 ^ 128 + 1, 2 ^ 128 - 1, 2 ^ 100, 7⟩, 2 ^ 127, 2 ^ 128⟩,
  ⟨⟨2 ^ 255, 2 ^ 255 + 12345, 2 ^ 254 + 1, 2⟩, 2 ^ 200 + 3, 2 ^ 255 - 1⟩,
  ⟨⟨word, word, word / 3, 1799⟩, word / 7, word⟩]

/-- One column of the file: each figure in quotes, because it can be longer than a JSON reader's own numbers. -/
def column (name : String) (value : Case → Nat) : String :=
  s!"  \"{name}\": [" ++ ", ".intercalate (cases.map fun c => s!"\"{value c}\"") ++ "]"

def main : IO Unit := do
  IO.println "{"
  IO.println (",\n".intercalate [
    column "totalShares" (·.books.totalShares), column "totalAssets" (·.books.totalAssets),
    column "lockedYield" (·.books.lockedYield), column "elapsed" (·.books.elapsed),
    column "assets" (·.assets), column "shares" (·.shares),
    column "liveAssets" (fun c => c.books.totalAssets - locked c.books true),
    column "previewDeposit" (fun c => previewDeposit c.books c.assets),
    column "previewWithdraw" (fun c => previewWithdraw c.books c.shares)])
  IO.println "}"
