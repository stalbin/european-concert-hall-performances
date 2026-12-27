import SwiftUI

/// Huvudskärmen: sök, ort, datum, filter och listan med föreställningar per dag.
/// Appens tre flikar: listan, kartan och sparade föreställningar.
struct MainTabs: View {
    @Environment(AppModel.self) private var model
    @State private var location = LocationProvider()
    @State private var favorites = Favorites()
    /// Skärmbilder till App Store: `-tab map` eller `-tab saved` öppnar fliken direkt
    @State private var tab = screenshotSetting("tab") ?? "list"

    var body: some View {
        TabView(selection: $tab) {
            ContentView()
                .tabItem { Label(L("tab_list"), systemImage: "music.note.list") }
                .tag("list")
            MapTab()
                .tabItem { Label(L("tab_map"), systemImage: "map") }
                .tag("map")
            SavedTab()
                .tabItem { Label(L("tab_saved"), systemImage: "star") }
                .badge(favorites.upcoming.count)
                .tag("saved")
        }
        .tint(Color.appPrimary)
        .environment(location)
        .environment(favorites)
        .task(id: model.schedule?.generated) {
            guard let s = model.schedule else { return }
            favorites.screenshotFill(from: s)
            favorites.update(from: s)
            if screenshotMode && screenshotSetting("shotNear") != nil && model.near == nil { model.setNear(location.location) }
        }
        // Nära mig: när positionen kommer slås filtret på
        .onChange(of: location.location) {
            if model.nearRequested, let l = location.location { model.setNear(l) }
        }
        .onChange(of: location.denied) { if location.denied { model.nearRequested = false } }
        // Tryck på en påminnelse: fliken Sparade
        .onReceive(NotificationCenter.default.publisher(for: .openSavedTab)) { _ in tab = "saved" }
    }
}

extension Notification.Name {
    static let openSavedTab = Notification.Name("openSavedTab")
}

struct ContentView: View {
    @Environment(AppModel.self) private var model
    @Environment(LocationProvider.self) private var location
    @Environment(\.openURL) private var openURL
    @State private var searchOpen = false
    @State private var showHouses = false
    @State private var showAbout = false
    @State private var showDate = false
    @State private var calendarFor: Performance?
    @FocusState private var focused: Bool
    /// Byggflödets skärmbilder till App Store: `-screenshots -shot houses` öppnar husvalet.
    private let shotHouses = screenshotMode
        && screenshotSetting("shot") == "houses"

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) { content }
                .background(Color.appBackground.ignoresSafeArea())
                .navigationTitle(L("app_name"))
                .navigationBarTitleDisplayMode(.inline)
                .toolbarBackground(Color.appBar, for: .navigationBar)
                .toolbarBackground(.visible, for: .navigationBar)
                .toolbarColorScheme(.dark, for: .navigationBar)
                .toolbar {
                    ToolbarItemGroup(placement: .topBarTrailing) {
                        Button {
                            if searchOpen { model.setQuery("") }
                            searchOpen.toggle()
                        } label: {
                            Image(systemName: searchOpen ? "xmark" : "magnifyingglass")
                        }
                        .tint(.white)
                        .accessibilityLabel(L(searchOpen ? "cd_search_close" : "cd_search_open"))
                        Button { showAbout = true } label: { Image(systemName: "info.circle") }
                            .tint(.white)
                            .accessibilityLabel(L("cd_about"))
                    }
                    ToolbarItemGroup(placement: .keyboard) {
                        Spacer()
                        Button(L("close")) { focused = false }
                    }
                }
        }
        .tint(Color.appPrimary)
        .sheet(isPresented: $showHouses) { HouseSheet() }
        .sheet(isPresented: $showAbout) { AboutSheet() }
        .onReceive(NotificationCenter.default.publisher(for: .showGuide)) { _ in showAbout = true }
        .sheet(isPresented: $showDate) {
            DateSheet(current: model.fromDate) { d in
                model.setFromDate(d)
                showDate = false
            }
        }
        .sheet(item: $calendarFor) { p in
            CalendarSheet(performance: p, house: model.schedule?.houseById[p.houseId]) { calendarFor = nil }
                .ignoresSafeArea()
        }
        .task(id: model.schedule != nil) {
            if shotHouses && model.schedule != nil { showHouses = true }
        }
    }

    @ViewBuilder private var content: some View {
        if let schedule = model.schedule {
            // Provperiodens dygn kvar och Lås upp appen (inte på butiksbilderna)
            if !screenshotMode || screenshotSetting("shot") == "unlock" { TrialBanner() }
            if searchOpen {
                RoundField(icon: "magnifyingglass", placeholder: L("search_placeholder"),
                           text: Binding(get: { model.query }, set: { model.setQuery($0) }),
                           busy: model.filtering && model.filteringFrom == "query", clearLabel: L("cd_clear_search"),
                           focused: $focused)
                    .padding(.horizontal, 16).padding(.top, 12)
            }
            if model.near == nil { cityDateRow }
            suggestions
            filterRow(schedule)
            if location.denied && model.nearRequested {
                Text(L("location_denied"))
                    .font(.caption2).foregroundStyle(Color.appDim)
                    .padding(.horizontal, 16).padding(.bottom, 4)
            }
            PerformanceList(schedule: schedule, onOpen: openPerformance, addToCalendar: { calendarFor = $0 })
        } else if model.loading {
            Spacer()
            ProgressView()
            Spacer()
        } else {
            Spacer()
            Text(L(model.error == nil ? "no_performances" : "error_no_data"))
                .multilineTextAlignment(.center).padding(24)
            Button(L("retry")) { Task { await model.refresh() } }
            Spacer()
        }
    }

    private var cityDateRow: some View {
        let today = Day.today()
        let dateLabel = model.fromDate.map {
            L("from_date", formatDay($0, patternKey: $0.y != today.y ? "fmt_short_year" : "fmt_short"))
        } ?? L("from_today")
        return HStack(spacing: 8) {
            RoundField(icon: "mappin.and.ellipse", placeholder: L("city_placeholder"),
                       text: Binding(get: { model.city }, set: { model.setCity($0) }),
                       busy: model.filtering && (model.filteringFrom == "city" || model.filteringFrom == "all"),
                       clearLabel: L("cd_all_cities"), focused: $focused)
            Button { showDate = true } label: {
                HStack(spacing: 6) {
                    if model.filtering && model.filteringFrom == "date" {
                        ProgressView().controlSize(.small)
                    } else {
                        Image(systemName: "calendar")
                    }
                    Text(dateLabel).lineLimit(1)
                }
                .font(.subheadline.weight(.medium))
                .padding(.horizontal, 12)
                .frame(height: 44)
                .background(Capsule().fill(model.fromDate != nil ? Color.appSecondaryContainer : Color.clear))
                .overlay(Capsule().strokeBorder(Color.appDim.opacity(0.45)))
                .foregroundStyle(Color.appPrimary)
            }
            .buttonStyle(.plain)
            .fixedSize()
        }
        .padding(.horizontal, 16).padding(.top, 12)
    }

    /// Förslag på orter medan man skriver.
    @ViewBuilder private var suggestions: some View {
        let typed = model.city.trimmingCharacters(in: .whitespaces)
        let list: [String] = {
            if typed.isEmpty { return [] }
            let t = typed.folded
            var labels: [String] = []
            for c in model.knownCities {
                let label = cityLabel(c)
                if labels.contains(label) { continue }
                let f = label.folded
                if f != t && (f.contains(t) || Cities.shared.variants(label).contains { $0.hasPrefix(t) }) {
                    labels.append(label)
                }
            }
            return Array(labels.sorted().prefix(8))
        }()
        if !list.isEmpty {
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(list, id: \.self) { c in
                        Chip(text: c, selected: false) {
                            model.setCity(c)
                            focused = false
                        }
                    }
                }
                .padding(.horizontal, 16).padding(.vertical, 4)
            }
        }
    }

    private func filterRow(_ schedule: Schedule) -> some View {
        let n = model.selectedHouses.count
        let houseLabel: String
        switch n {
        case 0: houseLabel = L("all_houses")
        case 1: houseLabel = schedule.houseById[model.selectedHouses.first!]?.name(for: appLang) ?? P("n_houses", 1)
        default: houseLabel = P("n_houses", n)
        }
        return ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                Chip(text: location.locating && model.nearRequested ? L("locating") : L("near_me"),
                     selected: model.near != nil, busy: model.filtering && model.filteringFrom == "near") { toggleNear() }
                Chip(text: houseLabel, selected: n > 0, trailingIcon: "chevron.down",
                     busy: model.filtering && model.filteringFrom == "houses") { showHouses = true }
                ForEach(schedule.genres, id: \.self) { g in
                    Chip(text: genreLabel(g), selected: model.selectedGenres.contains(g),
                         busy: model.filtering && model.filteringFrom == "genre:\(g)") { model.toggleGenre(g) }
                }
            }
            .padding(.horizontal, 16).padding(.vertical, 8)
        }
    }

    private func toggleNear() {
        if model.near != nil || model.nearRequested {
            model.nearRequested = false
            model.setNear(nil)
        } else {
            model.nearRequested = true
            if let l = location.location { model.setNear(l) }
            location.request()
        }
    }

    private func openPerformance(_ p: Performance, tickets: Bool) {
        openLink(for: p, house: model.schedule?.houseById[p.houseId], tickets: tickets, openURL: openURL)
    }
}

/// Rundad textruta med ikon, snurrande hjul medan listan räknas om och en knapp som tömmer rutan.
struct RoundField: View {
    let icon: String
    let placeholder: String
    @Binding var text: String
    var busy = false
    var clearLabel = ""
    var focused: FocusState<Bool>.Binding

    var body: some View {
        HStack(spacing: 8) {
            Image(systemName: icon).foregroundStyle(Color.appDim)
            TextField(placeholder, text: $text)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .submitLabel(.done)
                .focused(focused)
                .onSubmit { focused.wrappedValue = false }
            if busy {
                ProgressView().controlSize(.small)
            } else if !text.isEmpty {
                Button {
                    text = ""
                    focused.wrappedValue = false
                } label: {
                    Image(systemName: "xmark.circle.fill").foregroundStyle(Color.appDim)
                }
                .buttonStyle(.borderless)
                .accessibilityLabel(clearLabel)
            }
        }
        .padding(.horizontal, 14)
        .frame(height: 44)
        .overlay(Capsule().strokeBorder(Color.appDim.opacity(0.45)))
    }
}

/// Filterknapp ("chip").
struct Chip: View {
    let text: String
    let selected: Bool
    var trailingIcon: String?
    var busy = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 5) {
                if busy && trailingIcon == nil {
                    ProgressView().controlSize(.mini)
                } else if selected && trailingIcon == nil {
                    Image(systemName: "checkmark").font(.caption.weight(.bold))
                }
                Text(text).font(.subheadline).lineLimit(1)
                if let trailingIcon {
                    if busy { ProgressView().controlSize(.mini) } else { Image(systemName: trailingIcon).font(.caption) }
                }
            }
            .padding(.horizontal, 12)
            .frame(height: 34)
            .background(RoundedRectangle(cornerRadius: 8).fill(selected ? Color.appSecondaryContainer : Color.clear))
            .overlay(RoundedRectangle(cornerRadius: 8).strokeBorder(selected ? Color.clear : Color.appDim.opacity(0.45)))
            .foregroundStyle(selected ? Color.appOnSecondaryContainer : Color.primary)
        }
        .buttonStyle(.plain)
    }
}
