// Adaptador de medición. La dependencia Cppleste se obtiene por separado.
// Una unidad de compilación permite instanciar la plantilla init_object.
#include "Carts/Celeste.cpp"
#include "CelesteUtils.h"
#include <cstdio>
#include <cstdlib>

int main(int argc, char **argv) {
    // Uso: ./piloto [trazas.csv] > pares.csv
    if (argc > 2) return 2;
    FILE *log = argc == 2 ? std::fopen(argv[1], "w") : nullptr;
    if (argc == 2 && !log) return 1;
    if (log) std::fprintf(log, "id,delay,t,x,y,vx,vy,rx,ry,grace,buffer,dashes,dash_time,freeze,prev_jump,prev_dash,buttons,terminal,reward\n");
    std::puts("id,width,gap,rise,j,plan,offset,direction,nominal,delayed");
    PICO8<Celeste> p;
    auto &g = p.game();
    int id = 0;
    for (int width : {0, 2}) { // 0 extiende el destino hasta el borde derecho
        for (int gap = 1; gap <= 8; ++gap) {
            for (int rise = -2; rise <= 5; ++rise) {
                int left = 40 + 8 * gap, top = 88 - 8 * rise;
                int right = width ? left + width * 8 : 128;
                for (int x = 0; x < 16; ++x) {
                    for (int y = 0; y < 16; ++y) {
                        bool start = x < 5 && y >= 11;
                        bool target = x*8 >= left && x*8 < right && y*8 >= top;
                        p.mset(x, y, (start || target) ? 32 : 0);
                    }
                }
                utils::load_room(p, 0);
                for (int j = 0; j <= 18; ++j) {
                    for (int plan = 0; plan < 49; ++plan, ++id) {
                        int dir = plan ? 1 + (plan-1)/24 : 0;
                        int offset = plan ? 2 + (plan-1)%24 : -1;
                        auto trial = [&](int delay) {
                            // Reconstrucción desde el principio de cada episodio.
                            // Solo se usan bloques estáticos y un jugador.
                            g.objects.clear();
                            g.delay_restart = g.freeze = g.frames = 0;
                            g.has_dashed = false;
                            utils::place_maddy(p, 16, 80, 0, 0, 1, 0, 6, 1);
                            for (int t = 0; t < 70; ++t) {
                                bool jump = t == j+delay, dash = dir && t == j+offset;
                                int buttons = 2 + 16*jump + 32*dash + 4*(dash && dir==2);
                                p.set_btn_state(buttons);
                                if (log) {
                                    auto *s = static_cast<Celeste::player*>(g.get_player());
                                    std::fprintf(log, "%d,%d,%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%d,%d,%d,%d,%d,%d,%d,%d,",
                                        id, delay, t, int(s->x), int(s->y), s->spd.x, s->spd.y,
                                        s->rem.x, s->rem.y, s->grace, s->jbuffer, s->djump,
                                        s->dash_time, g.freeze, int(s->p_jump), int(s->p_dash), buttons);
                                }
                                p.step();
                                auto *q = g.get_player();
                                bool dead = !q || g.delay_restart;
                                bool success = !dead && q->x+1 >= left && q->x+7 <= right &&
                                    q->y+8 == top && q->is_solid(0,1) && q->spd.y == 0;
                                bool done = success || dead || t == 69;
                                if (log) std::fprintf(log, "%d,%d\n", int(done), int(success));
                                if (done) return int(success);
                            }
                            return 0;
                        };
                        int a = trial(0), b = trial(1);
                        std::printf("%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",
                                    id, width, gap, rise, j, plan, offset, dir, a, b);
                    }
                }
            }
        }
    }
    if (log && (std::ferror(log) || std::fclose(log))) return 1;
    return std::ferror(stdout) ? 1 : 0;
}
