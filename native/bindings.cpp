#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>

#include "Carts/Celeste.cpp"
#include "CelesteUtils.h"

namespace py = pybind11;
using namespace pybind11::literals;

namespace {
using Machine = PICO8<Celeste>;
using Objects = std::list<std::unique_ptr<Celeste::base_obj>>;
using Tiles = std::array<int, 256>;

enum Status { Running, Death, GoalReached, RoomExit, Timeout };

struct Initial {
    int x, y;
    double vx, vy, rx, ry;
    int grace, dashes;
};

struct Goal {
    int left, right, y;
    bool full_support;

    bool reached(const Celeste::player& p) const {
        const double a = p.x + p.hitbox.x;
        const double b = a + p.hitbox.w;
        const bool horizontal = full_support ? a >= left && b <= right : b > left && a < right;
        return horizontal && p.y + p.hitbox.y + p.hitbox.h == y
               && p.spd.y == 0 && p.is_solid(0, 1);
    }
};

struct Episode {
    int room;
    std::optional<Tiles> tiles;
    std::optional<Goal> goal;
    int horizon;
};

struct CartState {
    Celeste::Pair<int> room;
    int freeze, delay_restart, max_djump, frames;
    bool pause_player, has_dashed, has_key, next_rm, loop_mode, got_fruit, prev_got_fruit;

    explicit CartState(const Celeste& g)
        : room(g.room), freeze(g.freeze), delay_restart(g.delay_restart), max_djump(g.max_djump),
          frames(g.frames), pause_player(g.pause_player), has_dashed(g.has_dashed), has_key(g.has_key),
          next_rm(g.next_rm), loop_mode(g.loop_mode), got_fruit(g.got_fruit), prev_got_fruit(g.prev_got_fruit) {}

    void apply(Celeste& g) const {
        g.room = room;
        g.freeze = freeze;
        g.delay_restart = delay_restart;
        g.max_djump = max_djump;
        g.frames = frames;
        g.pause_player = pause_player;
        g.has_dashed = has_dashed;
        g.has_key = has_key;
        g.next_rm = next_rm;
        g.loop_mode = loop_mode;
        g.got_fruit = got_fruit;
        g.prev_got_fruit = prev_got_fruit;
    }
};

Objects clone_objects(const Objects& source, Machine& owner) {
    Objects result;
    for (const auto& object : source) {
        auto& copy = result.emplace_back(object ? object->clone() : nullptr);
        if (copy) {
            copy->p8 = owner;
            copy->g = owner.game();
        }
    }
    return result;
}

struct Snapshot {
    // clone() copies the reference wrappers. Keep their target alive until the clones are destroyed.
    std::shared_ptr<Machine> owner;
    std::shared_ptr<const Episode> episode;
    CartState cart;
    Objects objects;
    int buttons, frame;
    Status status;
};

class Simulator {
    std::shared_ptr<Machine> p8 = std::make_shared<Machine>();
    std::shared_ptr<const Episode> episode;
    const Tiles original_room_zero = tiles();
    int buttons = 0;
    int frame = 0;
    Status status = Running;

    void install_episode(std::shared_ptr<const Episode> next) {
        if (episode == next) {
            return;
        }
        // The only writable part of the cartridge map is room zero; flags are fixed by Cppleste.
        if (next->tiles || (episode && episode->tiles)) {
            const auto& room = next->tiles ? *next->tiles : original_room_zero;
            for (int i = 0; i < 256; ++i) {
                p8->mset(i % 16, i / 16, room[i]);
            }
        }
        episode = std::move(next);
    }

    Celeste::player* player() const {
        auto* p = p8->game().get_player();
        return p && p->type_id == Celeste::PLAYER ? static_cast<Celeste::player*>(p) : nullptr;
    }

    void tick(int action) {
        buttons = action;
        p8->set_btn_state(action);
        p8->step();
        ++frame;
        auto& g = p8->game();
        if (g.delay_restart) {
            status = Death;
        } else if (g.level_index() != episode->room) {
            status = RoomExit;
        } else {
            const auto* p = episode->goal ? player() : nullptr;
            if (p && episode->goal->reached(*p)) {
                status = GoalReached;
            } else if (frame == episode->horizon) {
                status = Timeout;
            }
        }
    }

    static py::tuple hitbox(const Celeste::base_obj& p) {
        return py::make_tuple(p.hitbox.x, p.hitbox.y, p.hitbox.w, p.hitbox.h);
    }

    static py::dict object_state(const Celeste::base_obj& p) {
        py::dict d("type"_a=p.type, "x"_a=p.x, "y"_a=p.y, "sprite"_a=p.spr,
                   "collideable"_a=p.collideable, "solids"_a=p.solids, "hitbox"_a=hitbox(p),
                   "vx"_a=p.spd.x, "vy"_a=p.spd.y, "rx"_a=p.rem.x, "ry"_a=p.rem.y);
        switch (p.type_id) {
            case Celeste::PLAYER_SPAWN: {
                const auto& o = static_cast<const Celeste::player_spawn&>(p);
                d["state"] = o.state; d["delay"] = o.delay; d["target"] = o.target;
                break;
            }
            case Celeste::PLATFORM: {
                const auto& o = static_cast<const Celeste::platform&>(p);
                d["direction"] = o.dir; d["last_x"] = o.last;
                break;
            }
            case Celeste::SPRING: {
                const auto& o = static_cast<const Celeste::spring&>(p);
                d["hide_in"] = o.hide_in; d["hide_for"] = o.hide_for; d["delay"] = o.delay;
                break;
            }
            case Celeste::FALL_FLOOR: {
                const auto& o = static_cast<const Celeste::fall_floor&>(p);
                d["state"] = o.state; d["delay"] = o.delay;
                break;
            }
            case Celeste::BIG_CHEST: {
                const auto& o = static_cast<const Celeste::big_chest&>(p);
                d["state"] = o.state; d["timer"] = o.timer;
                break;
            }
            case Celeste::BALLOON:
                d["timer"] = static_cast<const Celeste::balloon&>(p).timer;
                break;
            case Celeste::CHEST:
                d["timer"] = static_cast<const Celeste::chest&>(p).timer;
                break;
            case Celeste::FRUIT: {
                const auto& o = static_cast<const Celeste::fruit&>(p);
                d["start_y"] = o.start; d["phase"] = o.off;
                break;
            }
            case Celeste::FLY_FRUIT: {
                const auto& o = static_cast<const Celeste::fly_fruit&>(p);
                d["flying"] = o.fly; d["phase"] = o.step;
                break;
            }
            default:
                break;
        }
        return d;
    }

public:
    Simulator() {
        reset(0, std::nullopt, std::nullopt, std::nullopt, 600, 1);
    }

    void reset(int room, std::optional<Tiles> tile_ids, const std::optional<Initial>& initial,
               std::optional<Goal> goal, int horizon, int max_dashes) {
        if (room < 0 || room > 30 || horizon < 1 || (tile_ids && room != 0)) {
            throw std::invalid_argument("Configuración de episodio inválida");
        }
        if (tile_ids && std::any_of(tile_ids->begin(), tile_ids->end(), [](int id) {
                return id < 0 || id > 255;
            })) {
            throw std::invalid_argument("Identificador de tesela fuera de 0..255");
        }
        install_episode(std::make_shared<const Episode>(Episode{room, std::move(tile_ids), goal, horizon}));
        auto& g = p8->game();
        g.freeze = g.delay_restart = g.frames = 0;
        g.pause_player = g.has_dashed = g.has_key = g.next_rm = g.loop_mode = false;
        g.got_fruit = g.prev_got_fruit = false;
        g.max_djump = max_dashes;
        utils::load_room(*p8, room);
        if (initial) {
            const auto& i = *initial;
            utils::supress_object<Celeste::player_spawn>(*p8);
            utils::place_maddy(*p8, i.x, i.y, i.rx, i.ry, i.vx, i.vy, i.grace, i.dashes);
        }
        buttons = frame = 0;
        status = Running;
    }

    Tiles tiles() const {
        Tiles out;
        for (int i = 0; i < 256; ++i) {
            out[i] = p8->game().tile_at(i % 16, i / 16);
        }
        return out;
    }

    std::array<int, 256> tile_flags() const {
        std::array<int, 256> out;
        for (int i = 0; i < 256; ++i) {
            out[i] = p8->fget(i);
        }
        return out;
    }

    int step(int action) {
        if (action < 0 || action > 63) {
            throw std::invalid_argument("Máscara de botones fuera de 0..63");
        }
        if (status != Running) {
            throw std::logic_error("El episodio ha terminado");
        }
        tick(action);
        return status;
    }

    int advance(const std::string& actions) {
        if (std::any_of(actions.begin(), actions.end(), [](unsigned char a) { return a > 63; })) {
            throw std::invalid_argument("Máscara de botones fuera de 0..63");
        }
        const int start = frame;
        for (unsigned char a : actions) {
            if (status != Running) {
                break;
            }
            tick(a);
        }
        return frame - start;
    }

    std::unique_ptr<Snapshot> save() const {
        return std::unique_ptr<Snapshot>(new Snapshot{
            p8, episode, CartState(p8->game()), clone_objects(p8->game().objects, *p8),
            buttons, frame, status});
    }

    void restore(const Snapshot& snapshot) {
        auto objects = clone_objects(snapshot.objects, *p8);
        install_episode(snapshot.episode);
        auto& g = p8->game();
        snapshot.cart.apply(g);
        g.objects = std::move(objects);
        buttons = snapshot.buttons;
        p8->set_btn_state(buttons);
        frame = snapshot.frame;
        status = snapshot.status;
    }

    int get_status() const { return status; }
    int get_room() const { return p8->game().level_index(); }
    int get_frame() const { return frame; }

    py::dict observe() const {
        auto& g = p8->game();
        py::object character = py::none();
        if (const auto* p = player()) {
            character = py::dict("x"_a=p->x, "y"_a=p->y, "vx"_a=p->spd.x, "vy"_a=p->spd.y,
                "rx"_a=p->rem.x, "ry"_a=p->rem.y, "hitbox"_a=hitbox(*p),
                "on_ground"_a=p->is_solid(0, 1), "wall_left"_a=p->is_solid(-1, 0),
                "wall_right"_a=p->is_solid(1, 0), "wall_jump_left"_a=p->is_solid(-3, 0),
                "wall_jump_right"_a=p->is_solid(3, 0), "on_ice"_a=p->is_ice(0, 1),
                "grace"_a=p->grace, "jump_buffer"_a=p->jbuffer, "dashes"_a=p->djump,
                "dash_time"_a=p->dash_time, "dash_effect_time"_a=p->dash_effect_time,
                "dash_target"_a=py::make_tuple(p->dash_target.x, p->dash_target.y),
                "dash_accel"_a=py::make_tuple(p->dash_accel.x, p->dash_accel.y),
                "prev_jump"_a=p->p_jump, "prev_dash"_a=p->p_dash, "facing_left"_a=p->flip.x);
        }
        py::list objects;
        for (const auto& o : g.objects) {
            if (o && o->type_id != Celeste::PLAYER) {
                objects.append(object_state(*o));
            }
        }
        return py::dict("player"_a=character, "objects"_a=objects, "room"_a=g.level_index(),
            "frame"_a=frame, "room_frame"_a=g.frames, "buttons"_a=buttons, "freeze"_a=g.freeze,
            "restart_delay"_a=g.delay_restart, "pause_player"_a=g.pause_player,
            "max_dashes"_a=g.max_djump, "has_dashed"_a=g.has_dashed, "has_key"_a=g.has_key,
            "got_fruit"_a=g.got_fruit, "prev_got_fruit"_a=g.prev_got_fruit);
    }
};
}

PYBIND11_MODULE(_native, m) {
    py::class_<Initial>(m, "Initial").def(py::init<int, int, double, double, double, double, int, int>());
    py::class_<Goal>(m, "Goal").def(py::init<int, int, int, bool>());
    py::class_<Snapshot>(m, "Snapshot");
    py::class_<Simulator>(m, "Simulator")
        .def(py::init<>())
        .def("reset", &Simulator::reset)
        .def("step", &Simulator::step)
        .def("advance", &Simulator::advance)
        .def("save", &Simulator::save)
        .def("restore", &Simulator::restore)
        .def("observe", &Simulator::observe)
        .def("tiles", &Simulator::tiles)
        .def("tile_flags", &Simulator::tile_flags)
        .def_property_readonly("status", &Simulator::get_status)
        .def_property_readonly("room", &Simulator::get_room)
        .def_property_readonly("frame", &Simulator::get_frame);
}
