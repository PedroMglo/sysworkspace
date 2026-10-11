/*
 * hypr-csd: módulo GTK3 que dá uma barra de título (com botão de fechar) às janelas
 * GTK3 que não a têm quando o compositor anuncia decorações do lado do servidor.
 * O Hyprland anuncia-as mas não desenha barras, por isso essas janelas ficavam sem
 * forma de as fechar com o rato. Em X11/GNOME (sem esse anúncio) não faz nada.
 *
 * Carregado via GTK_PATH + GTK_MODULES (~/.config/uwsm/env-hyprland).
 * Só usa API pública estável do GTK3/GObject, por isso não precisa de gtk3-devel:
 *   gcc -O2 -Wall -shared -fPIC -o libhypr-csd.so hypr-csd.c \
 *       -l:libgtk-3.so.0 -l:libgdk-3.so.0 -l:libgobject-2.0.so.0
 */
typedef unsigned long GType;
typedef int gboolean;
typedef void *gpointer;
typedef void (*GCallback)(void);
typedef struct _GObject GObject;
typedef struct _GtkWidget GtkWidget;
typedef struct _GdkDisplay GdkDisplay;
typedef struct _GTypeInstance GTypeInstance;

enum { GTK_WINDOW_TOPLEVEL = 0 };
enum { GDK_WINDOW_TYPE_HINT_NORMAL = 0, GDK_WINDOW_TYPE_HINT_DIALOG = 1 };

extern gpointer g_type_class_ref(GType type);
extern gboolean g_type_check_instance_is_a(GTypeInstance *instance, GType type);
extern void g_signal_override_class_handler(const char *name, GType type, GCallback handler);
extern void g_signal_chain_from_overridden_handler(gpointer instance, ...);
extern unsigned long g_signal_connect_data(gpointer instance, const char *signal, GCallback handler,
                                           gpointer data, gpointer destroy, int flags);
extern gpointer g_object_get_data(GObject *object, const char *key);
extern void g_object_set_data(GObject *object, const char *key, gpointer data);

extern GType gtk_window_get_type(void);
extern GType gtk_offscreen_window_get_type(void);
extern GType gdk_wayland_display_get_type(void);
extern gboolean gdk_wayland_display_prefers_ssd(GdkDisplay *display);
extern GdkDisplay *gtk_widget_get_display(GtkWidget *widget);
extern gboolean gtk_window_get_decorated(GtkWidget *window);
extern int gtk_window_get_window_type(GtkWidget *window);
extern int gtk_window_get_type_hint(GtkWidget *window);
extern GtkWidget *gtk_window_get_titlebar(GtkWidget *window);
extern const char *gtk_window_get_title(GtkWidget *window);
extern void gtk_window_set_titlebar(GtkWidget *window, GtkWidget *titlebar);
extern GtkWidget *gtk_header_bar_new(void);
extern void gtk_header_bar_set_title(GtkWidget *bar, const char *title);
extern void gtk_header_bar_set_show_close_button(GtkWidget *bar, gboolean setting);
extern void gtk_header_bar_set_decoration_layout(GtkWidget *bar, const char *layout);
extern void gtk_widget_show(GtkWidget *widget);

#define IS_A(obj, type) g_type_check_instance_is_a((GTypeInstance *)(obj), (type))
#define TITLEBAR_KEY "hypr-csd-titlebar"

static void sync_title(GtkWidget *window, gpointer pspec, GtkWidget *bar)
{
    (void)pspec;
    if (gtk_window_get_titlebar(window) == bar)
        gtk_header_bar_set_title(bar, gtk_window_get_title(window));
}

static gboolean needs_titlebar(GtkWidget *window)
{
    if (IS_A(window, gtk_offscreen_window_get_type()) || g_object_get_data((GObject *)window, TITLEBAR_KEY))
        return 0;
    if (gtk_window_get_window_type(window) != GTK_WINDOW_TOPLEVEL)
        return 0;
    if (!gtk_window_get_decorated(window) || gtk_window_get_titlebar(window) != 0)
        return 0;
    int hint = gtk_window_get_type_hint(window);
    if (hint != GDK_WINDOW_TYPE_HINT_NORMAL && hint != GDK_WINDOW_TYPE_HINT_DIALOG)
        return 0;
    GdkDisplay *display = gtk_widget_get_display(window);
    return display && IS_A(display, gdk_wayland_display_get_type()) && gdk_wayland_display_prefers_ssd(display);
}

static void window_realize(GtkWidget *window)
{
    if (needs_titlebar(window)) {
        GtkWidget *bar = gtk_header_bar_new();
        gtk_header_bar_set_show_close_button(bar, 1);
        gtk_header_bar_set_decoration_layout(bar, ":close");
        gtk_header_bar_set_title(bar, gtk_window_get_title(window));
        gtk_widget_show(bar);
        gtk_window_set_titlebar(window, bar);
        g_object_set_data((GObject *)window, TITLEBAR_KEY, bar);
        g_signal_connect_data(window, "notify::title", (GCallback)sync_title, bar, 0, 0);
    }
    g_signal_chain_from_overridden_handler(window);
}

void gtk_module_init(int *argc, char ***argv)
{
    (void)argc;
    (void)argv;
    /* Os sinais de GtkWidget só existem depois de a classe ser inicializada. */
    g_type_class_ref(gtk_window_get_type());
    g_signal_override_class_handler("realize", gtk_window_get_type(), (GCallback)window_realize);
}
