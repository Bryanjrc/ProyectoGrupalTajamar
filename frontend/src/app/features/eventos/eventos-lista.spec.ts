import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { EventosLista } from './eventos-lista';

describe('Gestión de eventos', () => {
  async function calendario(propio: boolean, dia = '2099-04-04') {
    TestBed.configureTestingModule({
      imports: [EventosLista],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    const fixture = TestBed.createComponent(EventosLista);
    const http = TestBed.inject(HttpTestingController);
    const evento = {
      id_evento: 8, titulo: 'Charla', tipo_evento: 'CONFERENCIA', puede_gestionar: propio,
      fecha_inicio: `${dia}T10:00:00`, fecha_fin: `${dia}T12:00:00`,
      id_etiqueta: 1, nombre_etiqueta: 'IA', estado: 'PROGRAMADO', asistentes: [], grupos: [],
    };
    fixture.componentInstance.mes.set(dia.slice(0, 7));
    http.expectOne('/api/v1/eventos').flush([evento]);
    http.expectOne('/api/v1/eventos/etiquetas').flush([{ id_etiqueta: 1, nombre_etiqueta: 'IA' }]);
    await fixture.whenStable();
    return { fixture, http, evento, root: fixture.nativeElement as HTMLElement };
  }

  it('oculta la gestión para los demás asistentes', async () => {
    const { root } = await calendario(false);
    expect(root.querySelector('.ed-hero h1')?.textContent).toBe('Charla');
    expect(root.querySelector('.ed-actions')).toBeNull();
    expect(root.textContent).toContain('Inscribirme');
  });

  it('cierra la inscripción aunque el evento siga marcado como programado', async () => {
    const { root } = await calendario(false, '2020-04-04');
    expect(root.textContent).toContain('Las inscripciones están cerradas');
    expect(root.textContent).not.toContain('Inscribirme');
  });

  it('edita el título y actualiza la ficha sin recargar', async () => {
    const { root, fixture, http, evento } = await calendario(true);
    root.querySelector<HTMLButtonElement>('.ed-actions button')!.click();
    await fixture.whenStable();
    const titulo = root.querySelector<HTMLInputElement>('#ev-titulo')!;
    expect(titulo.value).toBe('Charla');
    titulo.value = 'Charla actualizada';
    titulo.dispatchEvent(new Event('input'));
    root.querySelector<HTMLButtonElement>('button[form="evento-form"]')!.click();
    const req = http.expectOne({ method: 'PUT', url: '/api/v1/eventos/8' });
    expect(req.request.body.titulo).toBe(titulo.value);
    req.flush({ ...evento, titulo: titulo.value });
    await fixture.whenStable();
    expect(root.querySelector('.ed-hero h1')?.textContent).toBe('Charla actualizada');
    http.verify();
  });

  it('solo elimina al confirmar y retira el evento de la lista', async () => {
    const { root, fixture, http } = await calendario(true);
    const abrir = root.querySelector<HTMLButtonElement>('.ed-actions .btn--ghost')!;
    const dialogo = root.querySelector('dialog')!;
    // jsdom no implementa los métodos del diálogo nativo.
    dialogo.showModal ??= () => { dialogo.open = true; };
    dialogo.close ??= () => { dialogo.open = false; };
    abrir.click();
    expect(dialogo.open).toBe(true);
    dialogo.querySelector<HTMLButtonElement>('.btn--secondary')!.click();
    expect(dialogo.open).toBe(false);
    http.expectNone('/api/v1/eventos/8');
    abrir.click();
    dialogo.querySelector<HTMLButtonElement>('.btn--danger')!.click();
    http.expectOne({ method: 'DELETE', url: '/api/v1/eventos/8' })
      .flush(null, { status: 204, statusText: 'No Content' });
    await fixture.whenStable();
    expect(fixture.componentInstance.eventos()).toHaveLength(0);
    http.verify();
  });
});
