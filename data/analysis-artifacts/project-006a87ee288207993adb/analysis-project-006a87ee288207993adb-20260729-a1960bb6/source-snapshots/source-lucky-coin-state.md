# Public game state code (bounded snapshot)

Source: src/managers/GameState.js

saveGame() {
    localStorage.setItem('score', this.score);
    localStorage.setItem('coins', JSON.stringify(this.coins));
    localStorage.setItem('helpers', JSON.stringify(this.helpers));
    localStorage.setItem('slimes', JSON.stringify(this.slimes));
    localStorage.setItem('currentLevel', this.currentLevel);
    localStorage.setItem('levelTimeLeft', this.levelTimeLeft);
    localStorage.setItem('levelTargetScore', this.levelTargetScore);
}
