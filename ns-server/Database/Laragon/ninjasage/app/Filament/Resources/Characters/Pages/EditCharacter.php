<?php

namespace App\Filament\Resources\Characters\Pages;

use App\Filament\Resources\Characters\CharacterResource;
use App\Models\CharacterPet;
use App\Models\Item;
use App\Models\Pet;
use App\Models\Skill;
use App\Models\XP;
use App\Services\Amf\RewardGrantService;
use Filament\Actions\Action;
use Filament\Actions\ActionGroup;
use Filament\Actions\DeleteAction;
use Filament\Forms\Components\Select;
use Filament\Forms\Components\TextInput;
use Filament\Notifications\Notification;
use Filament\Resources\Pages\EditRecord;

class EditCharacter extends EditRecord
{
    protected static string $resource = CharacterResource::class;

    public function hasCombinedRelationManagerTabsWithContent(): bool
    {
        return true;
    }

    protected function getHeaderActions(): array
    {
        return [
            ActionGroup::make([
                $this->maxLevelAction(),
                $this->currencyAction(),
                $this->itemsAction(),
                $this->skillsAction(),
                $this->petsAction(),
            ])
                ->label('Gifts')
                ->icon('heroicon-o-gift')
                ->color('success')
                ->button(),
            DeleteAction::make(),
        ];
    }

    /** Level 85 with the XP the game expects at the cap; rank raised to Mentor if below Sannin. */
    private function maxLevelAction(): Action
    {
        return Action::make('giftMaxLevel')
            ->label('Max level (85)')
            ->icon('heroicon-o-arrow-trending-up')
            ->requiresConfirmation()
            ->action(function () {
                $char = $this->record;
                $char->level = 85;
                $char->xp = (int) (XP::where('level', 84)->value('character_xp') ?? $char->xp);
                if ($char->rank < 8) {
                    $char->rank = 9;
                }
                $char->save();
                $this->refreshFormData(['level', 'xp', 'rank']);
                $this->done("{$char->name} is now level 85.");
            });
    }

    private function currencyAction(): Action
    {
        return Action::make('giftCurrency')
            ->label('Gold, tokens, TP, SS')
            ->icon('heroicon-o-banknotes')
            ->schema([
                TextInput::make('gold')->numeric()->minValue(0)->default(0),
                TextInput::make('tokens')->numeric()->minValue(0)->default(0)->helperText('Tokens belong to the account.'),
                TextInput::make('tp')->label('Talent Points')->numeric()->minValue(0)->default(0),
                TextInput::make('ss')->label('Sage Souls')->numeric()->minValue(0)->default(0),
            ])
            ->action(function (array $data) {
                $char = $this->record;
                $char->gold += (int) $data['gold'];
                $char->tp += (int) $data['tp'];
                $char->ss += (int) $data['ss'];
                $char->save();
                if ((int) $data['tokens'] > 0 && $char->user) {
                    $char->user->tokens += (int) $data['tokens'];
                    $char->user->save();
                }
                $this->refreshFormData(['gold', 'tp', 'ss']);
                $this->done('Currency added.');
            });
    }

    private function itemsAction(): Action
    {
        return Action::make('giftItems')
            ->label('Items')
            ->icon('heroicon-o-briefcase')
            ->schema([
                Select::make('items')
                    ->label('Items (search by name or ID)')
                    ->multiple()
                    ->required()
                    ->searchable()
                    ->getSearchResultsUsing(fn (string $search) => $this->search(Item::query(), 'item_id', $search))
                    ->getOptionLabelsUsing(fn (array $values) => $this->labels(Item::query(), 'item_id', $values)),
                TextInput::make('quantity')->numeric()->minValue(1)->default(1)
                    ->helperText('Only matters for stackable items (materials, consumables).'),
            ])
            ->action(function (array $data) {
                $grant = app(RewardGrantService::class);
                foreach ($data['items'] as $id) {
                    $grant->grant($this->record, $id . ':' . max(1, (int) $data['quantity']));
                }
                $this->done(count($data['items']) . ' item(s) given. Refresh the inventory tabs to see them.');
            });
    }

    private function skillsAction(): Action
    {
        return Action::make('giftSkills')
            ->label('Skills')
            ->icon('heroicon-o-bolt')
            ->schema([
                Select::make('skills')
                    ->label('Skills (search by name or ID)')
                    ->multiple()
                    ->required()
                    ->searchable()
                    ->getSearchResultsUsing(fn (string $search) => $this->search(Skill::query(), 'skill_id', $search))
                    ->getOptionLabelsUsing(fn (array $values) => $this->labels(Skill::query(), 'skill_id', $values)),
            ])
            ->action(function (array $data) {
                $grant = app(RewardGrantService::class);
                foreach ($data['skills'] as $id) {
                    $grant->grant($this->record, $id);
                }
                $this->done(count($data['skills']) . ' skill(s) given. Equip them in-game under Skills.');
            });
    }

    private function petsAction(): Action
    {
        return Action::make('giftPets')
            ->label('Pets')
            ->icon('heroicon-o-sparkles')
            ->schema([
                Select::make('pets')
                    ->label('Pets (search by name or ID)')
                    ->multiple()
                    ->required()
                    ->searchable()
                    ->getSearchResultsUsing(fn (string $search) => $this->search(Pet::query(), 'pet_id', $search))
                    ->getOptionLabelsUsing(fn (array $values) => $this->labels(Pet::query(), 'pet_id', $values)),
                TextInput::make('level')->numeric()->minValue(1)->maxValue(85)->default(85),
            ])
            ->action(function (array $data) {
                $level = max(1, min(85, (int) $data['level']));
                $xp = $level > 1 ? (int) (XP::where('level', $level - 1)->value('pet_xp') ?? 0) : 0;
                foreach ($data['pets'] as $petId) {
                    $pet = CharacterPet::firstOrNew(['character_id' => $this->record->id, 'pet_id' => $petId]);
                    $pet->name ??= Pet::where('pet_id', $petId)->value('name') ?? 'Pet';
                    if (!$pet->exists || $pet->level < $level) {
                        $pet->level = $level;
                        $pet->xp = $xp;
                    }
                    $pet->save();
                }
                $this->done(count($data['pets']) . " pet(s) at level {$level} or higher.");
            });
    }

    private function search($query, string $key, string $search): array
    {
        return $query->where(fn ($q) => $q->where('name', 'like', "%{$search}%")->orWhere($key, 'like', "%{$search}%"))
            ->orderBy('name')->limit(50)->get([$key, 'name'])
            ->mapWithKeys(fn ($r) => [$r->{$key} => "{$r->name} ({$r->{$key}})"])->all();
    }

    private function labels($query, string $key, array $values): array
    {
        return $query->whereIn($key, $values)->get([$key, 'name'])
            ->mapWithKeys(fn ($r) => [$r->{$key} => "{$r->name} ({$r->{$key}})"])->all();
    }

    private function done(string $message): void
    {
        Notification::make()->title($message)->success()->send();
    }
}
