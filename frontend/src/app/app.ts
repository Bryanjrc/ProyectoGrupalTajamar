import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { Nieve } from './shared/nieve';
import { Trineo } from './shared/navidad/trineo';
import { AdornosFondo } from './shared/navidad/adornos-fondo';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet, Nieve, Trineo, AdornosFondo],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {}
