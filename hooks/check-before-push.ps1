# Run before every push, from the repository folder. Lists any commit not yet
# on origin/main whose message carries a trailer line that must stay out.
$a = 'Co-Auth' + 'ored-By'
$b = 'Clau' + 'de-Session'
$bad = git log origin/main..HEAD --format=%B | Select-String -Pattern "^($a|$b):"
if ($bad) {
    $bad
    Write-Host "Do not push: a commit message above carries a trailer line."
    exit 1
}
Write-Host "No such trailer lines. Safe to push."
