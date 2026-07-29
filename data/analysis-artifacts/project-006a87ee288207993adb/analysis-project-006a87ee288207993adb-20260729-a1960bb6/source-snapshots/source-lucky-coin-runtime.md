# Public game runtime code (bounded snapshot)

Source: src/core/CoinGame.js

import GameState from '../managers/GameState.js';
import UIManager from '../managers/UIManager.js';
import ResourceLoader from '../managers/ResourceLoader.js';
import AnimationManager from '../managers/AnimationManager.js';
import GameConfig from '../config/GameConfig.js';
import Coin from '../entities/Coin.js';
import Slime from '../entities/Slime.js';

const config = {
    type: Phaser.AUTO,
    parent: 'game-container',
    pixelArt: true,
    input: {
        activePointers: 3,
        touch: true,
        mouse: true
    }
};
